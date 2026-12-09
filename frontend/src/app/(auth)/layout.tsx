import type { ReactNode } from "react";

export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="relative flex min-h-dvh items-center justify-center overflow-hidden px-4 py-10">
      <div aria-hidden className="hero-glow pointer-events-none absolute inset-0 -z-10" />
      {children}
    </div>
  );
}
