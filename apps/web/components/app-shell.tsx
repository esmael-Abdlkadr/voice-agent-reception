"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";
import {
  BookOpen,
  Bot,
  CalendarDays,
  ClipboardCheck,
  LogOut,
  Mic,
  Phone,
  PhoneCall,
  Radio,
  Settings,
  Users,
  Wrench,
} from "lucide-react";
import { useAuth } from "@/components/auth-provider";
import { NewWorkspaceModal } from "@/components/new-workspace-modal";
import { WorkspaceSwitcher } from "@/components/workspace-switcher";
import type { WorkspaceRole } from "@/lib/types";

const navItems: {
  href: string;
  label: string;
  icon: typeof Radio;
  minRole: WorkspaceRole;
}[] = [
  { href: "/call", label: "Test call", icon: Mic, minRole: "viewer" },
  { href: "/", label: "Live", icon: Radio, minRole: "admin" },
  { href: "/calls", label: "Calls", icon: PhoneCall, minRole: "viewer" },
  { href: "/reservations", label: "Reservations", icon: CalendarDays, minRole: "viewer" },
  { href: "/guests", label: "Guests", icon: Users, minRole: "admin" },
  { href: "/quality", label: "Quality", icon: ClipboardCheck, minRole: "admin" },
  { href: "/agent", label: "Agent", icon: Bot, minRole: "admin" },
  { href: "/numbers", label: "Numbers", icon: Phone, minRole: "admin" },
  { href: "/knowledge", label: "Knowledge", icon: BookOpen, minRole: "admin" },
  { href: "/tools", label: "Tools", icon: Wrench, minRole: "admin" },
];

export function AppShell({
  children,
  requires,
}: {
  children: React.ReactNode;
  /** Minimum workspace role required to view this page. */
  requires?: WorkspaceRole;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const {
    status,
    user,
    logout,
    refresh,
    setCurrentWorkspaceId,
    hasAccess,
    newWorkspaceModalOpen,
    closeNewWorkspaceModal,
  } = useAuth();

  useEffect(() => {
    if (status === "anonymous") router.replace("/login");
  }, [router, status]);

  const firstAllowed = navItems.find((i) => hasAccess(i.minRole))?.href;
  const blocked = requires !== undefined && !hasAccess(requires);
  useEffect(() => {
    if (status === "authenticated" && blocked && firstAllowed && pathname === "/") {
      router.replace(firstAllowed);
    }
  }, [status, blocked, firstAllowed, pathname, router]);

  if (status !== "authenticated") {
    return (
      <div className="grid min-h-screen place-items-center bg-ink-950 px-4">
        <div className="rounded-xl border border-ink-800 bg-ink-900 px-5 py-4 text-sm text-ink-300">
          Checking your session...
        </div>
      </div>
    );
  }

  const visibleNav = navItems.filter((i) => hasAccess(i.minRole));
  const accessDenied = requires !== undefined && !hasAccess(requires);

  const links = visibleNav.map((item) => {
    const active =
      item.href === "/"
        ? pathname === "/"
        : pathname === item.href || pathname.startsWith(`${item.href}/`);
    return (
      <Link
        key={item.href}
        href={item.href}
        aria-current={active ? "page" : undefined}
        className={`flex shrink-0 items-center gap-2.5 rounded-md px-3 py-2 text-sm transition ${
          active
            ? "bg-ink-900 font-medium text-ink-100"
            : "text-ink-400 hover:bg-ink-900/60 hover:text-ink-200"
        }`}
      >
        <item.icon className={`h-4 w-4 ${active ? "text-accent-400" : ""}`} />
        {item.label}
      </Link>
    );
  });

  function signOut() {
    logout();
    router.replace("/login");
  }

  return (
    <div className="flex min-h-screen flex-col bg-ink-950 text-ink-100 lg:flex-row">
      <header className="sticky top-0 z-20 border-b border-ink-800 bg-ink-950 lg:hidden">
        <div className="flex items-center justify-between px-4 pt-3">
          <span className="text-sm font-semibold tracking-tight">VoiceOps</span>
          <button type="button" onClick={signOut} className="p-2 text-ink-400" aria-label="Sign out">
            <LogOut className="h-4 w-4" />
          </button>
        </div>
        <nav className="flex gap-1 overflow-x-auto px-2 py-2">{links}</nav>
      </header>

      <aside className="sticky top-0 hidden h-screen w-60 shrink-0 flex-col border-r border-ink-800 lg:flex">
        <div className="px-5 py-5">
          <div className="mb-5 text-sm font-semibold tracking-tight">VoiceOps</div>
          <WorkspaceSwitcher />
        </div>
        <nav className="flex flex-1 flex-col gap-0.5 overflow-y-auto px-3">{links}</nav>
        <div className="border-t border-ink-800 px-3 py-3">
          <div className="px-3 pb-2">
            <div className="truncate text-xs font-medium text-ink-200">{user?.name}</div>
            <div className="truncate text-xs text-ink-500">
              {user?.is_guest ? "Deleted after 2 days" : user?.email}
            </div>
          </div>
          <button
            type="button"
            onClick={signOut}
            className="flex w-full items-center gap-2 rounded-md px-3 py-2 text-sm text-ink-400 transition hover:bg-ink-900 hover:text-ink-200"
          >
            <LogOut className="h-4 w-4" />
            Sign out
          </button>
        </div>
      </aside>

      <main className="min-w-0 flex-1 bg-ink-950">
        {accessDenied ? (
          <div className="mx-auto max-w-2xl px-4 pb-16 pt-8 sm:px-8">
            <div className="grid place-items-center rounded-2xl border border-ink-800 bg-ink-900/30 py-20 text-center">
              <div className="mb-3 grid h-11 w-11 place-items-center rounded-full border border-ink-800 bg-ink-900 text-ink-500">
                <Settings className="h-5 w-5" />
              </div>
              <h2 className="text-base font-medium text-ink-200">
                You don&apos;t have access to this page
              </h2>
              <p className="mt-1 max-w-sm text-sm text-ink-500">
                This is a configuration area for workspace admins and owners.
                Your role here is read-only.
              </p>
              <Link
                href="/call"
                className="mt-5 rounded-lg bg-accent-400 px-3.5 py-2 text-sm font-medium text-ink-950 transition hover:bg-accent-300"
              >
                Back to Test call
              </Link>
            </div>
          </div>
        ) : (
          children
        )}
      </main>

      <NewWorkspaceModal
        open={newWorkspaceModalOpen}
        onClose={closeNewWorkspaceModal}
        onCreated={async (id) => {
          closeNewWorkspaceModal();
          await refresh();
          setCurrentWorkspaceId(id);
        }}
      />
    </div>
  );
}
