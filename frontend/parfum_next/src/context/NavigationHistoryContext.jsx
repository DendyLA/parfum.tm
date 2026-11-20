'use client';

import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { usePathname, useRouter } from "next/navigation";

const STORAGE_KEY = "parfum:navigation-history";
const MAX_STACK_LENGTH = 25;
const LOCALES = new Set(["ru", "tk"]);

const NavigationHistoryContext = createContext({
  canGoBack: false,
  goBack: () => {},
});

function readStack() {
  try {
    const parsed = JSON.parse(sessionStorage.getItem(STORAGE_KEY) || "[]");
    return Array.isArray(parsed)
      ? parsed.filter(item => typeof item === "string" && item)
      : [];
  } catch {
    return [];
  }
}

function writeStack(stack) {
  try {
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify(stack));
  } catch {
    return;
  }
}

function getCurrentHref() {
  if (typeof window === "undefined") return "";
  return `${window.location.pathname}${window.location.search}`;
}

function withoutLocale(href) {
  if (typeof window === "undefined") return href;

  try {
    const url = new URL(href, window.location.origin);
    const segments = url.pathname.split("/");

    if (LOCALES.has(segments[1])) {
      segments.splice(1, 1);
    }

    return `${segments.join("/") || "/"}${url.search}`;
  } catch {
    return href;
  }
}

function normalizeStack(rawStack, currentHref) {
  const stack = rawStack.slice();
  const lastHref = stack[stack.length - 1];
  const previousHref = stack[stack.length - 2];

  if (!lastHref) return [currentHref];
  if (lastHref === currentHref) return stack;

  if (previousHref === currentHref) {
    return stack.slice(0, -1);
  }

  if (withoutLocale(lastHref) === withoutLocale(currentHref)) {
    return [...stack.slice(0, -1), currentHref];
  }

  const existingIndex = stack.lastIndexOf(currentHref);
  if (existingIndex !== -1) {
    return stack.slice(0, existingIndex + 1);
  }

  return [...stack, currentHref].slice(-MAX_STACK_LENGTH);
}

export function NavigationHistoryProvider({ children }) {
  const pathname = usePathname();
  const router = useRouter();
  const historyRef = useRef([]);
  const [canGoBack, setCanGoBack] = useState(false);

  const setStack = useCallback((stack) => {
    historyRef.current = stack;
    setCanGoBack(stack.length > 1);
    writeStack(stack);
  }, []);

  useEffect(() => {
    const currentHref = getCurrentHref();
    if (!currentHref) return;

    setStack(normalizeStack(readStack(), currentHref));
  }, [pathname, setStack]);

  const goBack = useCallback((fallbackHref) => {
    const stack = historyRef.current;
    const currentHref = getCurrentHref();
    const targetHref = stack[stack.length - 2];

    if (targetHref && targetHref !== currentHref) {
      setStack(stack.slice(0, -1));
      router.back();
      return true;
    }

    if (fallbackHref) {
      setStack([fallbackHref]);
      router.push(fallbackHref);
      return true;
    }

    return false;
  }, [router, setStack]);

  const value = useMemo(
    () => ({ canGoBack, goBack }),
    [canGoBack, goBack]
  );

  return (
    <NavigationHistoryContext.Provider value={value}>
      {children}
    </NavigationHistoryContext.Provider>
  );
}

export const useNavigationHistory = () => useContext(NavigationHistoryContext);
