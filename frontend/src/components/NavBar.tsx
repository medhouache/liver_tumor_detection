import Link from "next/link";
import { Logo } from "./Logo";

export function NavBar() {
  return (
    <header className="sticky top-0 z-30 bg-bg/85 backdrop-blur-md border-b border-border">
      <div className="mx-auto max-w-7xl px-6 h-16 flex items-center justify-between">
        <Link href="/" className="flex items-center hover:opacity-90 transition-opacity">
          <Logo size={32} />
        </Link>
        <nav className="flex items-center gap-2">
          <Link
            href="/"
            className="text-sm font-medium text-ink-muted hover:text-primary px-3 py-1.5 rounded-md transition-colors"
          >
            New scan
          </Link>
          <a
            href="https://github.com/"
            target="_blank"
            rel="noreferrer"
            className="text-xs text-ink-soft px-3 py-1.5 hidden md:inline-block"
          >
            Docs
          </a>
        </nav>
      </div>
    </header>
  );
}
