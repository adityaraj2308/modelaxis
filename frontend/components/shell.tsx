"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState, useEffect } from "react";
import * as Dialog from "@radix-ui/react-dialog";
import {
  Sun,
  Moon,
  Search,
  X,
  Menu,
  LayoutDashboard,
  MessageSquare,
  KeyRound,
  Activity,
  FlaskConical,
  Settings,
  CreditCard,
  History,
  Users,
  Shield,
  Box,
  PanelLeftClose,
} from "lucide-react";
import { Button } from "./ui/button";
const routes = [
  ["Overview", "/workspace", LayoutDashboard],
  ["Playground", "/workspace/playground", MessageSquare],
  ["Activity", "/workspace/activity", Activity],
  ["API keys", "/workspace/keys", KeyRound],
  ["History", "/workspace/history", History],
  ["Intelligence Studio", "/workspace/studio", FlaskConical],
  ["Adaptive routing", "/workspace/routing", FlaskConical],
  ["Analytics", "/workspace/analytics", Activity],
  ["Subscription", "/workspace/subscription", CreditCard],
  ["Platform admin", "/workspace/admin", Shield],
  ["Budgets & usage", "/workspace/billing", CreditCard],
  ["Team", "/workspace/team", Users],
  ["Providers & settings", "/workspace/settings", Settings],
  ["Audit trail", "/workspace/audit", Shield],
] as const;
export function Logo() {
  return (
    <span className="logo">
      <svg width="29" height="29" viewBox="0 0 40 40" aria-hidden="true">
        <path
          d="M5 29 20 4l15 25H5Zm7-12 8 19 8-19H12Z"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
        />
      </svg>
      ModelAxis<span className="logo-period">.</span>
    </span>
  );
}
export function Shell({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const router = useRouter();
  const workspace = path.startsWith("/workspace");
  const [light, setLight] = useState(false),
    [open, setOpen] = useState(false),
    [mobile, setMobile] = useState(false),
    [collapsed, setCollapsed] = useState(false),
    [query, setQuery] = useState("");
  useEffect(() => {
    const value = localStorage.getItem("modelaxis-theme") === "light";
    setLight(value);
    document.documentElement.dataset.theme = value ? "light" : "dark";
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key === "k") {
        e.preventDefault();
        setOpen((v) => !v);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);
  function theme() {
    setLight(!light);
    document.documentElement.dataset.theme = !light ? "light" : "dark";
    localStorage.setItem("modelaxis-theme", !light ? "light" : "dark");
  }
  return (
    <>
      <a href="#main" className="skip">
        Skip to content
      </a>
      <header className="topbar">
        <Link href="/" aria-label="ModelAxis home">
          <Logo />
        </Link>
        <nav
          aria-label="Main navigation"
          className={mobile ? "public-nav mobile-open" : "public-nav"}
        >
          {[
            ["Models", "/models"],
            ["Rankings", "/rankings"],
            ["Pricing", "/pricing"],
            ["Docs", "/docs"],
          ].map(([name, url]) => (
            <Link
              onClick={() => setMobile(false)}
              className={path === url ? "active" : ""}
              href={url}
              key={url}
            >
              {name}
            </Link>
          ))}
        </nav>
        <div className="header-actions">
          <button
            className="command-trigger"
            onClick={() => setOpen(true)}
            aria-label="Search navigation"
          >
            <Search size={16} />
            <span>Quick navigation</span>
            <kbd>⌘ K</kbd>
          </button>
          <button
            className="icon-button"
            onClick={theme}
            aria-label={light ? "Use dark theme" : "Use light theme"}
          >
            {light ? <Moon size={18} /> : <Sun size={18} />}
          </button>
          <Button asChild variant="outline">
            <Link href="/workspace">Console</Link>
          </Button>
          <button
            className="icon-button mobile-toggle"
            aria-label="Toggle menu"
            onClick={() => setMobile(!mobile)}
          >
            <Menu size={20} />
          </button>
        </div>
      </header>
      <div
        className={
          workspace ? `console-layout ${collapsed ? "collapsed" : ""}` : ""
        }
      >
        {workspace && (
          <aside className="sidebar">
            <div className="sidebar-heading">
              <span>WORKSPACE</span>
              <button
                className="icon-button"
                aria-label="Collapse sidebar"
                onClick={() => setCollapsed(!collapsed)}
              >
                <PanelLeftClose size={17} />
              </button>
            </div>
            <nav aria-label="Workspace navigation">
              {routes.map(([name, url, Icon]) => (
                <Link
                  title={name}
                  key={url}
                  href={url}
                  className={path === url ? "selected" : ""}
                >
                  <Icon size={18} />
                  <span>{name}</span>
                </Link>
              ))}
            </nav>
            <div className="sidebar-bottom">
              <Box size={18} />
              <span>
                Local-first infrastructure
                <br />
                <small>Your models. Your control.</small>
              </span>
            </div>
          </aside>
        )}
        <main id="main" className={workspace ? "console-main" : "public-main"}>
          {children}
        </main>
      </div>
      {!workspace && (
        <footer>
          <Link href="/">
            <Logo />
          </Link>
          <p>Every model. One axis.</p>
          <div>
            <Link href="/docs">Documentation</Link>
            <Link href="/status">System status</Link>
            <Link href="/workspace">Open console</Link>
          </div>
          <small>Built for deliberate model decisions.</small>
        </footer>
      )}
      <Dialog.Root open={open} onOpenChange={setOpen}>
        <Dialog.Portal>
          <Dialog.Overlay className="dialog-overlay" />
          <Dialog.Content className="command-dialog">
            <Dialog.Title>Go somewhere</Dialog.Title>
            <Dialog.Description>
              Find a page in ModelAxis. Press Escape to close.
            </Dialog.Description>
            <input
              aria-label="Find a page"
              autoFocus
              placeholder="Search pages…"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
            <div className="command-results">
              {[
                ...routes.map(([n, u]) => [n, u]),
                ["Model catalogue", "/models"],
                ["Documentation", "/docs"],
              ]
                .filter(([n]) => n.toLowerCase().includes(query.toLowerCase()))
                .map(([n, u]) => (
                  <button
                    key={u}
                    onClick={() => {
                      setOpen(false);
                      router.push(u);
                    }}
                  >
                    {n}
                  </button>
                ))}
            </div>
            <Dialog.Close
              className="dialog-close"
              aria-label="Close navigation"
            >
              <X size={20} />
            </Dialog.Close>
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>
    </>
  );
}
