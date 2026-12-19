# NAS setup

How the home NAS is prepared to host MyCoach's MVP: what is installed, why each piece is there, and how to set it up again from scratch. Written for someone who has never administered a NAS. The reasons behind the choices are in [ADR 0030](../decisions/0030-mvp-hosting-on-the-home-nas.md); this page is the practical side.

> **TL;DR**
> - The NAS will run the same Docker image as the computer, keep the coach's data in one shared folder, and serve the app to the phone, at home and away, through a private network that only the athlete's devices join. Nothing is open on the internet box.
> - Six things are in place: the container package, a dedicated shared folder with daily snapshots, SSH for administration, the private network (Tailscale) with HTTPS, two-step sign-in, and automatic important updates.
> - Still to do: the encrypted copy off the NAS (before any real data move), then the app itself, once the repository's part is built ([ADR 0031](../decisions/0031-open-the-build-phase-for-the-mvp-hosting.md)).

This page names no account, address, machine name or identifier: each appears as a placeholder such as `<nas-user>`. The real values belong in a private administration note kept outside the repository, with the passwords in a password manager.

## The picture

```mermaid
flowchart LR
    subgraph away["Anywhere: home Wi-Fi or mobile network"]
        phone["Phone<br/>browser, Tailscale app"]
    end
    subgraph home["Home network"]
        computer["Computer<br/>development, tests,<br/>builds the image"]
        subgraph nas["NAS, always on"]
            ts["Tailscale package<br/>private network, HTTPS"]
            subgraph cm["Container Manager"]
                app["MyCoach container<br/>(Planned)"]
            end
            folder[("Shared folder<br/>data/ and private/")]
            snap["Snapshot Replication<br/>daily snapshots"]
        end
    end
    offsite[("Encrypted copy off the NAS<br/>(to do)")]

    phone -- "private network, HTTPS" --> ts
    ts -- "forwards to" --> app
    app -- "reads and writes" --> folder
    snap -. "keeps past versions of" .-> folder
    folder -. "Hyper Backup, encrypted" .-> offsite
    computer -- "SSH, home network only" --> nas
    computer -. "carries the built image" .-> cm
```

What a request from the phone goes through, once the app runs:

```mermaid
sequenceDiagram
    participant P as Phone (Tailscale on)
    participant T as Tailscale on the NAS
    participant A as MyCoach container
    participant F as Shared folder
    P->>T: https://#lt;machine#gt;.#lt;tailnet#gt;.ts.net, over the private network
    Note over T: Ends HTTPS with a certificate the phone trusts
    T->>A: Forwards to the app, on the NAS's loopback address only
    Note over A: Checks the device token (Planned)
    A->>F: Reads or writes the coach's files
    A-->>P: The page or the answer
```

How the coach's data are protected, each layer against a different loss:

| Layer | Protects against | Does not protect against | State |
| --- | --- | --- | --- |
| Two mirrored disks (RAID 1) | One disk dying | A deletion, a bad write, ransomware, theft, fire: both disks change together | In place |
| Daily snapshots | A deletion or a bad write, undone by going back to a past day | Losing the NAS itself: snapshots live on the same disks | In place |
| Encrypted copy off the NAS, with versions kept | Losing the NAS (theft, fire, failure of both disks) | A bad write or ransomware noticed after the oldest version kept | To do, before the data move |

## Each piece, and why

| Piece | What it is | Why it is there | Settings that matter |
| --- | --- | --- | --- |
| DSM, the NAS's operating system | The system the NAS runs | Every other piece depends on it; its security fixes protect the health data | A version that still gets security fixes; important updates installed automatically |
| Two-step sign-in | A code from a phone app on top of the password | The NAS holds health data and all the household's backups | On for every administrator account; recovery codes kept in the password manager |
| Container Manager | The vendor's Docker package (DSM 7.2 and later) | Runs MyCoach's image as on the computer, with no change; its Project view runs a Compose file | Installed; nothing else to set until the first start |
| Shared folder | One folder of the NAS, dedicated to the app | Keeps the coach's data apart from everything else, with its own permissions and snapshots | Neutral name; read and write for the administrator account only, no access for anyone else or guests; recycle bin for administrators |
| Snapshot Replication | The package that takes snapshots of a shared folder | Lets the athlete go back to yesterday's data after a mistake or a bug | Daily, at night, the last 14 kept; on the app's folder only |
| SSH | A remote command line on the NAS | Needed to read the account's ids, run Tailscale's commands and, later, load the image | On, never forwarded on the internet box |
| Tailscale | A private network joining only the athlete's devices, end-to-end encrypted | Reaches the app from the phone at home and away, with nothing open on the internet box; gives HTTPS with a certificate the phone trusts, so the app can be installed | A neutral machine name (it appears in public certificate logs); MagicDNS and HTTPS certificates on; `serve`, never `funnel` |
| Hyper Backup | The vendor's backup package | Makes the encrypted copy off the NAS | To do: client-side encryption, daily, several versions kept (rotation), the key kept outside the NAS |

What was considered and not used:
- **QuickConnect**, the vendor's remote access service: it relays the vendor's own applications only, not a third-party container such as MyCoach. It also refuses to open the Tailscale package's page.
- **A port opened on the internet box** with the NAS's reverse proxy: it would expose the NAS, which holds all the household's backups, to the whole internet.
- **A database**: the coach's data stay files, as on the computer ([ADR 0030](../decisions/0030-mvp-hosting-on-the-home-nas.md), D).

## Step by step

Each step names the DSM screen to open. Labels are those of DSM 7.2 in English; other languages and versions may word them differently.

### 1. Check the NAS

1. **Control Panel > Info Center**: note the DSM version and the memory. Container Manager needs DSM 7.2 or later.
2. **Storage Manager**: the volume should be RAID 1 or SHR across both disks, so one dying disk loses nothing, and formatted in **Btrfs**. Snapshots (step 5) and data checksums (step 4) exist only on Btrfs; an ext4 volume cannot be converted in place, so without Btrfs the snapshot layer is missing and the copy off the NAS must be more frequent.

### 2. Keep DSM safe

1. **Control Panel > Update & Restore > Update Settings**: install important updates automatically.
2. **Personal > Security > 2-Factor Authentication** (or the account's security settings): turn it on, and save the recovery codes in the password manager.

Do not upgrade DSM beyond the version the vendor offers on the device without reading its release notes: a major upgrade cannot be undone, and may remove packages.

### 3. Install Container Manager

1. **Package Center**: search for Container Manager, install it.
2. Open it: a **Project** entry in its menu confirms it can run a Compose file.

### 4. Create the app's shared folder

1. **Control Panel > Shared Folder > Create**: a neutral name, on the main volume.
2. Hide it from network browsing, and hide sub-folders and files from users without permission. Both only hide; the permissions below are what protect.
3. Keep the recycle bin, restricted to administrators.
4. Do not encrypt the folder for now: an encrypted shared folder must be unlocked after each restart, or the app starts without its data. The copy off the NAS is the one encrypted.
5. Turn data checksums on if offered: they detect silent corruption on the disks.
6. Permissions: read and write for `<nas-user>`, the account used over SSH in step 6, whose ids the container will run with; no access for every other account and for guests.
7. Inside the folder, create two empty sub-folders, `data` and `private`. They stay empty until the data move.

### 5. Take daily snapshots

1. **Package Center**: install Snapshot Replication.
2. **Snapshots**: select the app's folder only, then **Settings**.
3. **Schedule**: daily, at a time the app is not used, such as 3:00.
4. **Retention**: keep the last 14 snapshots.
5. Take one by hand (**Snapshot > Take a Snapshot**) to check it works.

### 6. Turn SSH on, and read the account's ids

1. **Control Panel > Terminal & SNMP**: enable SSH. Never forward its port on the internet box.
2. From the computer, on the home network: `ssh <nas-user>@<nas-local-address>`
3. On the NAS: `id`. The `uid` and `gid` it prints are those the container will use to write in the shared folder (`MYCOACH_UID`, `MYCOACH_GID`). They are not the computer's.

If SSH does not answer, check that the computer is on the same network as the NAS, and that no VPN client on the computer sends local traffic into its tunnel (most have an option such as "LAN discovery" or "allow local network"). That option was not always enough: with it, the NAS's page answered but not every SSH command worked, until the VPN was disconnected for the time of the administration.

### 7. Join the NAS to the private network

1. **Package Center**: install Tailscale. Open its page from the NAS's local address (`https://<nas-local-address>:5001`, accepting the NAS's own certificate warning once), not through QuickConnect, which refuses it. Or, over SSH: `sudo /var/packages/Tailscale/target/bin/tailscale up` and open the link it prints.
2. Sign in to a Tailscale account (free personal plan).
3. In Tailscale's admin console, **Machines**: rename the NAS with a neutral name. It will appear in public certificate logs.
4. **DNS**: MagicDNS on, then HTTPS Certificates on.
5. **Machines**, the NAS's menu: **Disable key expiry**. Otherwise Tailscale signs the NAS out after some months by default, and the phone loses the app away from home until someone signs it in again.
6. On the phone: install the Tailscale app, sign in to the same account.
7. **Access controls**: Tailscale's default policy lets every device of the tailnet reach every other. That is what ADR 0009 asks while the tailnet holds only the athlete's own devices, signed in to their account. Before inviting anyone, sharing a machine or adding a device that is not the athlete's, write an access rule that lets only the athlete's devices reach the NAS.

### 8. Check the private network and HTTPS from the phone

On the NAS over SSH, except item 3, done on the phone:
1. `sudo /var/packages/Tailscale/target/bin/tailscale status` lists the NAS and the phone. The full name is `<machine>.<tailnet>.ts.net`, the tailnet's name being shown in the admin console's **DNS** page.
2. Serve DSM's page for a moment, as a stand-in for the app: `sudo /var/packages/Tailscale/target/bin/tailscale serve --bg 5000`
3. On the phone, Wi-Fi off, Tailscale on: open `https://<machine>.<tailnet>.ts.net`. DSM's sign-in page with a valid padlock means the private network, the name and the certificate all work.
4. Stop serving it: `sudo /var/packages/Tailscale/target/bin/tailscale serve reset`, then `sudo /var/packages/Tailscale/target/bin/tailscale serve status` shows nothing.

## Still to do

| Step | Needs | Tracked in |
| --- | --- | --- |
| The encrypted copy off the NAS, with Hyper Backup | A target off the NAS with room for a few megabytes | Issue #206 |
| The device token, checked by the API and entered once in the app | The repository's part, open by ADR 0031 | Issue #208 |
| The Compose override file for the NAS and the task that carries the image | The repository's part, open by ADR 0031 | Issue #209 |
| The first start of the app on the NAS, behind `tailscale serve` | #208, #209 | Issue #210 |
| The move of the data from the computer | The encrypted copy, the first start | Issue #211 |
| The app installed on the phone | The first start | Issue #212 |

## Keeping it healthy

- **Security fixes:** DSM installs important updates by itself. Once in a while, check that the version still gets fixes: when they stop, the NAS moves to its last DSM version, or the app moves elsewhere ([ADR 0030](../decisions/0030-mvp-hosting-on-the-home-nas.md), E).
- **The private network's key:** check once in a while that the NAS still shows key expiry disabled in the admin console (step 7); a NAS signed out loses the phone's access away from home.
- **Snapshots:** the Snapshot Replication overview shows the last snapshot of the folder; a day without one means the schedule stopped.
- **Disk health:** DSM's notifications (**Control Panel > Notification**) can send an email when a disk fails, so a mirrored disk is replaced before the second one goes.

<details>
<summary>In case it fails</summary>

- **The Tailscale package will not open:** DSM was opened through QuickConnect. Open it from the NAS's local address, or use the `tailscale up` command over SSH.
- **SSH or the NAS's page does not answer from the computer:** the computer is on another network (a guest Wi-Fi, a work VPN), or a VPN client routes local traffic into its tunnel.
- **The NAS's page answers but SSH commands misbehave:** disconnect the computer's VPN client for the time of the administration, even with its local network option on.
- **The phone shows a certificate warning:** HTTPS Certificates is off in the admin console's DNS page, or the name typed is not the full `<machine>.<tailnet>.ts.net`.
- **The padlock is valid but the page does not load:** the Tailscale package may run in a restricted network mode on DSM 7; Tailscale documents a `configure-host` step for it.

</details>

---

See also: [Deployment](../architecture/deployment.md), [ADR 0030](../decisions/0030-mvp-hosting-on-the-home-nas.md), [ADR 0009](../decisions/0009-phone-access.md), [ADR 0031](../decisions/0031-open-the-build-phase-for-the-mvp-hosting.md).
