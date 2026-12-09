"use client";

import {
  Clapperboard,
  Columns2,
  LayoutDashboard,
  Layers,
  LogOut,
  Settings,
  Sparkles,
} from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";

import { ThemeToggle } from "@/components/theme-toggle";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useLogout } from "@/lib/hooks/use-auth";
import { useHydrated } from "@/lib/hooks/use-hydrated";
import { useAuthStore } from "@/lib/stores/auth-store";
import { cn } from "@/lib/utils";

const NAV_ITEMS = [
  { href: "/dashboard", label: "Overview", icon: LayoutDashboard, enabled: true },
  { href: "/dashboard/videos", label: "Videos", icon: Clapperboard, enabled: true },
  { href: "/dashboard/compare", label: "Compare", icon: Columns2, enabled: false },
  { href: "/dashboard/assistant", label: "Assistant", icon: Sparkles, enabled: false },
  { href: "/dashboard/settings", label: "Settings", icon: Settings, enabled: false },
] as const;

export function DashboardShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const logout = useLogout();
  const email = useAuthStore((state) => state.user?.email);
  const hydrated = useHydrated();

  return (
    <div data-testid="dashboard-shell" className="flex min-h-dvh">
      <aside className="hidden w-64 flex-col border-r border-border/70 bg-card/40 backdrop-blur-xl md:flex">
        <div className="flex items-center gap-2 px-5 py-5 font-semibold tracking-tight">
          <span className="grid size-8 place-items-center rounded-lg bg-primary text-primary-foreground">
            <Layers className="size-4" />
          </span>
          VSR Studio
        </div>
        <nav className="flex flex-1 flex-col gap-1 px-3 py-2" aria-label="Dashboard">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active =
              item.href === "/dashboard" ? pathname === item.href : pathname.startsWith(item.href);
            if (!item.enabled) {
              return (
                <span
                  key={item.href}
                  aria-disabled="true"
                  className="flex items-center gap-3 rounded-lg px-3 py-2 text-sm text-muted-foreground/60"
                >
                  <Icon className="size-4" />
                  {item.label}
                  <Badge variant="outline" className="ml-auto text-[10px]">
                    soon
                  </Badge>
                </span>
              );
            }
            return (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition-colors hover:bg-accent hover:text-accent-foreground",
                  active && "bg-accent font-medium text-accent-foreground",
                )}
              >
                <Icon className="size-4" />
                {item.label}
              </Link>
            );
          })}
        </nav>
        <p className="px-5 py-4 text-xs text-muted-foreground">v0.1.0 · GPU worker: serialized</p>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between gap-3 border-b border-border/70 bg-background/60 px-4 py-3 backdrop-blur-xl md:px-6">
          <div className="min-w-0">
            <p className="text-[10px] uppercase tracking-widest text-muted-foreground">
              Workspace
            </p>
            <p className="truncate font-medium">
              {hydrated ? (email ?? "VSR Studio") : "VSR Studio"}
            </p>
          </div>
          <div className="flex items-center gap-2">
            <ThemeToggle testId="mode-toggle" />
            <Button
              variant="outline"
              size="sm"
              className="gap-2"
              onClick={() => logout.mutate()}
              disabled={logout.isPending}
            >
              <LogOut className="size-4" />
              <span className="hidden sm:inline">Sign out</span>
            </Button>
          </div>
        </header>

        <main className="flex-1 p-4 md:p-8">{children}</main>
      </div>
    </div>
  );
}
