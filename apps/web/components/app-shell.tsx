"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import {
  BookOpen,
  Bot,
  CalendarDays,
  ClipboardCheck,
  LogOut,
  Menu,
  MessagesSquare,
  Phone,
  PhoneCall,
  Radio,
  Settings,
  Users,
  Wrench,
  X,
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
  group: "Reception" | "Set up";
}[] = [
  { href: "/call", label: "Call Maya", icon: PhoneCall, minRole: "viewer", group: "Reception" },
  { href: "/", label: "Live", icon: Radio, minRole: "admin", group: "Reception" },
  { href: "/calls", label: "Calls", icon: MessagesSquare, minRole: "viewer", group: "Reception" },
  { href: "/reservations", label: "Reservations", icon: CalendarDays, minRole: "viewer", group: "Reception" },
  { href: "/guests", label: "Guests", icon: Users, minRole: "admin", group: "Reception" },
  { href: "/quality", label: "Quality", icon: ClipboardCheck, minRole: "admin", group: "Set up" },
  { href: "/agent", label: "Agent", icon: Bot, minRole: "admin", group: "Set up" },
  { href: "/numbers", label: "Numbers", icon: Phone, minRole: "admin", group: "Set up" },
  { href: "/knowledge", label: "Knowledge", icon: BookOpen, minRole: "admin", group: "Set up" },
  { href: "/tools", label: "Tools", icon: Wrench, minRole: "admin", group: "Set up" },
];

const NAV_GROUPS = ["Reception", "Set up"] as const;

export function AppShell({
  children,
  requires,
}: {
  children: React.ReactNode;
  requires?: WorkspaceRole;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const [menuOpen, setMenuOpen] = useState(false);
  const pagePosition = useRef(0);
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

  const nav = NAV_GROUPS.map((group) => {
    const items = visibleNav.filter((item) => item.group === group);
    if (items.length === 0) return null;
    return (
      <div key={group}>
        <h2 className="mb-1 px-3 text-sm text-ink-500">{group}</h2>
        {items.map((item) => {
          const active = pathname === item.href;
          return (
            <Link
              key={item.href}
              href={item.href}
              onClick={() => setMenuOpen(false)}
              aria-current={active ? "page" : undefined}
              className={`flex h-10 items-center gap-3 rounded-lg px-3 text-[0.9375rem] font-medium transition ${
                active ? "bg-accent-400 text-white" : "text-ink-300 hover:bg-ink-900 hover:text-ink-100"
              }`}
            >
              <item.icon className="h-[1.125rem] w-[1.125rem]" />
              {item.label}
            </Link>
          );
        })}
      </div>
    );
  });

  function toggleMenu() {
    const opening = !menuOpen;
    const position = window.scrollY;
    flushSync(() => setMenuOpen(opening));
    window.scrollTo(0, opening ? 0 : pagePosition.current);
    if (opening) pagePosition.current = position;
  }

  function signOut() {
    logout();
    router.replace("/login");
  }

  return (
    <div className="flex min-h-screen flex-col bg-ink-950 text-ink-100 lg:flex-row">
      <header className="sticky top-0 z-20 flex h-14 items-center justify-between border-b border-ink-800 bg-white px-5 lg:hidden">
        <span className="font-bold tracking-tight">VoiceOps</span>
        <button
          type="button"
          aria-expanded={menuOpen}
          aria-controls="menu"
          onClick={toggleMenu}
          className="-mr-2 flex h-11 items-center gap-2 rounded-lg px-2 font-medium"
        >
          {menuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          Menu
        </button>
      </header>

      <aside
        id="menu"
        className={`${
          menuOpen ? "flex" : "hidden"
        } flex-1 flex-col bg-white lg:sticky lg:top-0 lg:z-20 lg:flex lg:h-screen lg:w-[15.5rem] lg:flex-none lg:overflow-y-auto lg:border-r lg:border-ink-800`}
      >
        <div className="px-5 pb-5 pt-6">
          <div className="mb-5 hidden text-lg font-bold tracking-tight lg:block">VoiceOps</div>
          <WorkspaceSwitcher />
        </div>
        <nav className="flex flex-1 flex-col gap-6 px-3">{nav}</nav>
        <div className="mt-6 border-t border-ink-800 px-3 py-3">
          <div className="px-3 pb-1">
            <div className="truncate text-sm font-medium text-ink-100">{user?.name}</div>
            <div className="truncate text-sm text-ink-500">
              {user?.is_guest ? "Deleted after 2 days" : user?.email}
            </div>
          </div>
          <button
            type="button"
            onClick={signOut}
            className="flex h-10 w-full items-center gap-3 rounded-lg px-3 text-[0.9375rem] font-medium text-ink-300 transition hover:bg-ink-900 hover:text-ink-100"
          >
            <LogOut className="h-[1.125rem] w-[1.125rem]" />
            Sign out
          </button>
        </div>
      </aside>

      <main
        className={`${menuOpen ? "hidden lg:flex" : "flex"} min-w-0 flex-1 flex-col bg-ink-950 [&>*]:w-full`}
      >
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
                Back to the call page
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
