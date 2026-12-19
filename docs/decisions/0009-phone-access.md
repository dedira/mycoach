# 0009: Access from the phone

- **Status:** Accepted for the MVP by ADR 0030 (2026-12-19), with the NAS as host; deferred for the POC
- **Date:** 2026-11-26, deferred the same day, accepted for the MVP 2026-12-19
- **Related needs:** N-08, N-09, N-20
- **Related:** ADR 0003 (D-5), ADR 0006 (installable web app), ADR 0007 (the API, bound to `127.0.0.1` until this record), ADR 0002 (data location), [ADR 0030](0030-mvp-hosting-on-the-home-nas.md) (hosting the MVP on the home NAS, which accepts this record), [Deployment](../architecture/deployment.md), NFR-P1, NFR-P5, NFR-C1, NFR-A1, NFR-U1

> **TL;DR**
> - The API is reachable from the athlete's computer only. The phone needs four things, decided separately: a network path to the computer (1), a certificate the phone trusts (2), a proof that the caller is the athlete (3), and a place where HTTPS ends (4).
> - Accepted for the MVP, with the home NAS as host (ADR 0030): a private overlay network (Tailscale, free personal plan) joining the host and the phone (1.2), its certificate for a `ts.net` name (2.4), served by `tailscale serve` on the host (the NAS, for the MVP) in front of the API, which stays bound to `127.0.0.1` (4.3), and a secret device token checked by the API on every request (3.2), beside the overlay's own device check.
> - Why: it works at home and away with nothing open on the router, gives a certificate every phone trusts without installing anything, so the app installs on Android, and runs on Linux, macOS and Windows hosts alike. The price: a third party coordinates the network (it never sees the traffic), and the machine name appears in public certificate logs.
> - The fully self-hosted alternative, home Wi-Fi only with a private certificate authority installed on the phone, is kept as the fallback.

## Context

The API (ADR 0007) runs on the athlete's computer, published on `127.0.0.1:8000` only. The web app (ADR 0006) is a single-page app served by that API, meant to be installed on the phone. ADR 0006 and ADR 0007 both say this record blocks the first use from the phone.

What the phone needs:
- **A secure origin.** Chrome on Android offers to install a web app only from HTTPS (or `localhost` on the same device), and a service worker, needed for offline use, runs only from a secure origin. A certificate the phone does not trust gives at best a home-screen shortcut, not an installed app ([ADR 0006](0006-web-app-technology.md)).
- **A path to the computer**, at home at least; away from home is out of the POC (ADR 0003, D-5) but should not need a rewrite later.
- **Only the athlete may call it.** The API reads and writes health data (NFR-P1). Anyone on the home Wi-Fi (guests, other devices) must not reach it.

The forces:
- **Any host:** the athlete may run MyCoach on Linux, macOS or Windows (as for ADR 0008), under Docker.
- **Privacy:** data stays on the athlete's computer; anything a third party sees is limited to what the task needs and carries no direct identifier (NFR-P5).
- **Cost:** under 10 €/month in total (NFR-C1), most of it already spent on the model.
- **Little to maintain**, one maintainer with agents; a setup the athlete does once.
- **Replaceable** (NFR-A1): the API must not depend on the network product.

Four sub-decisions are independent and are decided separately: the network path (1), the certificate (2), authentication (3), and where HTTPS ends (4).

## Options considered

### 1. Network path from the phone

1. **Home Wi-Fi only:** the API listens on the computer's address on the local network.
   - Pros: no third party, no account, nothing to install on the phone.
   - Cons: no access away from home; every device on the Wi-Fi can reach the port, so authentication carries all the protection; the computer's local address may change (a DHCP reservation or a local name fixes it); the API must bind the local network interface instead of `127.0.0.1`.
2. **A private overlay network (Tailscale)** joining the computer and the phone, at home and away, peer to peer over WireGuard.
   - Pros: nothing open on the router or the Wi-Fi; the same address at home and away; only the athlete's devices are in the network; clients for Linux, macOS, Windows, Android and iOS; free personal plan (non-commercial use, up to 6 users, devices not capped).
   - Cons: a third party runs the coordination service: it knows the devices and their public addresses, not the traffic, which is end-to-end encrypted; an account and an app on the phone; the VPN slot of the phone is taken while it is on.
3. **Own WireGuard server** (on the computer or the router), with a port opened on the router and a dynamic DNS name.
   - Pros: no third party.
   - Cons: a port open to the internet, router configuration that depends on the athlete's box, dynamic DNS to maintain, keys to manage by hand: far more to set up and get wrong.
4. **A public tunnel** (Cloudflare Tunnel, Tailscale Funnel): the app reachable from anywhere on the internet.
   - Pros: no VPN on the phone.
   - Cons: the health data API exposed to the whole internet, protected by authentication alone; the tunnel provider terminates or relays the traffic; out of proportion for one athlete.

### 2. Certificate the phone trusts

1. **None, plain HTTP.**
   - Pros: nothing to do.
   - Cons: no installed app on Android, no service worker, the token and health data in clear on the Wi-Fi.
2. **A private certificate authority** (Caddy's internal authority or mkcert), its root installed on the phone.
   - Pros: no third party, works on the home network only.
   - Cons: the root to install on every phone by hand (on iOS, a profile then full trust; on Android, a user certificate, which Chrome trusts but not every app); a root that can sign any name, so its key must stay on the computer; whether Chrome then offers to install the app is reported to work, not documented; to redo for each new phone.
3. **A public certificate for a domain the athlete owns**, obtained by a DNS challenge and pointing to a private address.
   - Pros: trusted by every phone with nothing to install.
   - Cons: a domain to buy and renew (about 10 to 15 € a year), a DNS provider API token on the computer, renewal to automate; the host name appears in public certificate logs.
4. **The overlay network's certificate** (Tailscale issues a Let's Encrypt certificate for the machine's `ts.net` name), only with 1.2.
   - Pros: trusted by every phone with nothing to install; renewed by the overlay's tools; no domain to buy.
   - Cons: tied to 1.2; the machine name is published in public certificate logs, so it must not hold anything personal (name it, for instance, `coach`).

### 3. Authentication

1. **None: the network is the boundary.**
   - Pros: nothing to build.
   - Cons: with 1.1, anyone on the Wi-Fi reads the athlete's health data; with 1.2, any device later added to the overlay network does; the API has no protection of its own (NFR-A1).
2. **A secret device token:** a long random token, generated on the computer by a command, entered once in the app (or scanned as a QR code), kept by the app and sent as a bearer header; the API checks it on every route but health, in one place.
   - Pros: small (a setting, a dependency of the routes, a command), independent of the network product, testable; a lost phone is handled by generating a new token.
   - Cons: a shared secret stored in the browser's storage; no per-device revocation unless one token per device is kept.
3. **Passkeys (WebAuthn)** with a session cookie.
   - Pros: phishing-resistant, no secret to copy.
   - Cons: a registration flow, a session store, a recovery path: several days of work for one user; needs a secure origin and a stable host name anyway.
4. **The overlay network's identity** (Tailscale access rules limiting the computer to the athlete's devices; the API could read the caller's identity from `tailscale serve` headers).
   - Pros: nothing to type on the phone.
   - Cons: ties the API's security to one product (NFR-A1); identity headers can be trusted only when the API is reachable through `tailscale serve` alone.
5. **Client certificates (mutual TLS).**
   - Pros: strong, no token in the browser.
   - Cons: a certificate to install on the phone, poor support in installed web apps, the hardest to debug.

### 4. Where HTTPS ends

1. **Uvicorn itself**, with the certificate files.
   - Pros: no extra process.
   - Cons: renewal means restarting the server; the certificate files and keys mounted into the container.
2. **A reverse proxy container (Caddy)** in Compose, in front of the API.
   - Pros: automatic renewal (it can also obtain the overlay's certificate), static files and compression.
   - Cons: one more service and image to keep up.
3. **`tailscale serve` on the computer**, forwarding `https://<machine>.<tailnet>.ts.net` to `127.0.0.1:8000`, only with 1.2 and 2.4.
   - Pros: the API keeps listening on `127.0.0.1` only, so nothing reaches it from the Wi-Fi; certificate obtained and renewed by the overlay's client; no change to the Compose file; one command, the same on Linux, macOS and Windows.
   - Cons: tied to the overlay's client running on the host.

## Recommendation (to decide)

**1.2, a Tailscale overlay network; 2.4, its `ts.net` certificate; 4.3, `tailscale serve` in front of the API kept on `127.0.0.1`; 3.2, a device token checked by the API, plus an access rule of the overlay network allowing only the athlete's devices to reach the computer.**

- It is the only combination that gives an installable app on Android with nothing to install but the overlay's app, works at home and away, and opens nothing on the Wi-Fi or the router.
- The token keeps the API protected by itself, whatever the network: if the overlay is replaced (1.1 or 1.3), only the network changes. Passkeys (3.3) can replace it later if the app ever has several users.
- Cost: none (free personal plan).
- Privacy: the coordination service sees which devices join and their public addresses, never the traffic or the data; no health data leaves the computer through it (NFR-P5). The machine name is public in certificate logs, so it is neutral.

Fallback if a third party for the network is refused: **1.1 + 2.2 + 3.2 + 4.2**, home Wi-Fi only, a Caddy container with its internal authority, its root installed on the phone, and the same token. Whether Chrome then installs the app must be checked on the athlete's phone first.

## Decision

Deferred by the athlete on 2026-11-26: during the POC the web app is used in the browser of the athlete's computer, on `127.0.0.1`, so no access from the network is needed.

Accepted for the MVP on 2026-12-19 with [ADR 0030](0030-mvp-hosting-on-the-home-nas.md): the recommendation above, 1.2, 2.4, 4.3 and 3.2, with the home NAS in place of the computer.

## Revisited for the MVP (2026-12-15)

[ADR 0030](0030-mvp-hosting-on-the-home-nas.md), accepted on 2026-12-19, hosts the MVP on the home NAS, reached from the phone at home and away. The recommendation above holds, with the NAS in place of the computer: Tailscale and `tailscale serve` run on the NAS, the API checks a device token, still to build. The NAS vendor's own remote access service was considered and ruled out there: it does not relay third-party applications. The recommendation is accepted with it.

## Consequences (of the recommendation)

- The athlete installs Tailscale on the computer and the phone, enables HTTPS certificates for the tailnet, names the computer neutrally, and runs `tailscale serve` to forward HTTPS to `127.0.0.1:8000`; a mise task wraps the command and the docs describe the steps for Linux, macOS and Windows.
- The API gains a device token: a setting read from `.env`, a mise task that generates it, one dependency that checks it on every route but `/health`, a `401` `Problem` when it is missing or wrong, and its documentation in the OpenAPI document. Tests cover a missing, a wrong and a right token.
- The Compose file keeps publishing the API on `127.0.0.1` only.
- [Deployment](../architecture/deployment.md) and [Front end](../architecture/frontend.md) describe the access, and the app asks for the token on first launch.
- Reversal cost (NFR-A1): the network and the certificate live outside the code; replacing Tailscale changes the setup, not the API. The token stays.

Still to decide, each in its own record or change:
- The final data location (ADR 0002).
- Whether one token per device is needed, if the athlete uses several phones or tablets.
