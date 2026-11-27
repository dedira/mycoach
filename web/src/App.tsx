/**
 * The web app's root component: the query client, the router and the screens.
 */
import { QueryClientProvider, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { BrowserRouter, NavLink, Route, Routes, useLocation } from "react-router";

import { createAppQueryClient } from "./api/queryClient";
import { ScreenBoundary } from "./components/ScreenBoundary";
import { ChatScreen } from "./screens/ChatScreen";
import { NotFoundScreen } from "./screens/NotFoundScreen";
import { TodayScreen } from "./screens/TodayScreen";

/**
 * Show the app, the screen chosen from the address.
 *
 * @param props - How the app is set up.
 * @param props.retryDelayMs - Wait before trying a read again; the library's own when
 * left out.
 * @returns The app.
 */
export function App({ retryDelayMs }: { readonly retryDelayMs?: number }) {
  const [queryClient] = useState(() => createAppQueryClient(retryDelayMs));
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <header>
          <h1>MyCoach</h1>
          <nav aria-label="Screens">
            <NavLink to="/" end>
              Today
            </NavLink>
            <NavLink to="/chat">Chat</NavLink>
          </nav>
        </header>
        <main>
          <Screens />
        </main>
      </BrowserRouter>
    </QueryClientProvider>
  );
}

/**
 * Show the screen of the address, a failure of one screen kept to that screen; after a
 * failure, what was read is forgotten so that the screen opened again reads it afresh.
 * Following a link, even to the screen shown, reads again what failed to be read.
 *
 * @returns The screen.
 */
function Screens() {
  const location = useLocation();
  const queryClient = useQueryClient();
  useEffect(() => {
    void queryClient.refetchQueries(
      {
        type: "active",
        predicate: hasFailedToRead,
      },
      { cancelRefetch: false },
    );
  }, [location.key, queryClient]);
  return (
    <ScreenBoundary
      key={location.pathname}
      visit={location.key}
      onFailure={() => {
        queryClient.removeQueries();
      }}
    >
      <Routes>
        <Route path="/" element={<TodayScreen />} />
        <Route path="/chat" element={<ChatScreen />} />
        <Route path="*" element={<NotFoundScreen />} />
      </Routes>
    </ScreenBoundary>
  );
}

/**
 * Tell whether a query's last read failed.
 *
 * @param query - The query.
 * @param query.state - What it read last.
 * @param query.state.status - Whether that read failed.
 * @returns Whether it failed.
 */
function hasFailedToRead(query: { state: { status: string } }): boolean {
  return query.state.status === "error";
}
