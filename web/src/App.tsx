/**
 * The web app's root component: the query client, the router and the screens.
 */
import { QueryClientProvider } from "@tanstack/react-query";
import { useState } from "react";
import { BrowserRouter, NavLink, Route, Routes, useLocation } from "react-router";

import { createAppQueryClient } from "./api/queryClient";
import { ScreenBoundary } from "./components/ScreenBoundary";
import { NotFoundScreen } from "./screens/NotFoundScreen";
import { TodayScreen } from "./screens/TodayScreen";

/**
 * Show the app, the screen chosen from the address.
 *
 * @returns The app.
 */
export function App() {
  const [queryClient] = useState(createAppQueryClient);
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <header>
          <h1>MyCoach</h1>
          <nav aria-label="Screens">
            <NavLink to="/">Today</NavLink>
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
 * Show the screen of the address, a failure of one screen kept to that screen.
 *
 * @returns The screen.
 */
function Screens() {
  const location = useLocation();
  return (
    <ScreenBoundary key={location.pathname}>
      <Routes>
        <Route path="/" element={<TodayScreen />} />
        <Route path="*" element={<NotFoundScreen />} />
      </Routes>
    </ScreenBoundary>
  );
}
