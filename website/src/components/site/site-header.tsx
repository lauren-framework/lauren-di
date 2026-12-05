"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { TerminalSquare } from "lucide-react";
import { SITE } from "@/site.config";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { DocSearchDialog } from "@/components/site/doc-search-dialog";
import { MobileNav } from "@/components/site/mobile-nav";
import { ThemeToggle } from "@/components/site/theme-toggle";
import { LATEST_DOC_VERSION, PROJECT_VERSION, SITE_BASE_PATH } from "@/lib/docs-versions";

const NAV_LINKS = [
  { href: "/docs", label: "Docs" },
  { href: `/docs/${LATEST_DOC_VERSION}/getting-started`, label: "Get started" },
  { href: `/docs/${LATEST_DOC_VERSION}/${SITE.slugs.apiReference}`, label: "API" },
];

/**
 * Sticky site header: brand, primary navigation, global docs search and the
 * theme toggle.
 */
export function SiteHeader() {
  const pathname = usePathname();

  return (
    <header className="border-border bg-background/80 supports-[backdrop-filter]:bg-background/60 sticky top-0 z-40 w-full border-b backdrop-blur">
      <div className="mx-auto flex h-14 max-w-7xl items-center gap-3 px-4 sm:gap-4 sm:px-6">
        <MobileNav links={NAV_LINKS} />
        <Link href="/" className="flex items-center gap-2 pointer-coarse:min-h-11" aria-label={`${SITE.name} home`}>
          <img
            src={`${SITE_BASE_PATH}${SITE.logo.src}`}
            alt=""
            width={32}
            height={32}
            className="size-8 rounded-lg"
          />
          <span className="text-lg font-bold tracking-tight">{SITE.name}</span>
          <Badge
            variant="secondary"
            className="hidden font-mono text-xs sm:inline-flex"
          >
            v{PROJECT_VERSION}
          </Badge>
        </Link>
        <nav aria-label="Main" className="hidden items-center gap-1 md:flex">
          {NAV_LINKS.map((link) => (
            <Button
              key={link.href}
              asChild
              variant="ghost"
              size="sm"
              className={
                pathname === link.href || pathname.startsWith(`${link.href}/`)
                  ? "text-foreground"
                  : "text-muted-foreground"
              }
            >
              {/* aria-current marks the active section for screen readers; the
                  colour alone is not an accessible state (WCAG 1.4.1). Only the
                  docs routes get it — "Get started" and "API" both live under
                  /docs, so marking them too would claim two current pages. */}
              <Link
                href={link.href}
                aria-current={
                  link.href === "/docs" &&
                  (pathname === "/docs" || pathname.startsWith("/docs/"))
                    ? "page"
                    : undefined
                }
              >
                {link.label}
              </Link>
            </Button>
          ))}
          <Button asChild variant="ghost" size="sm" className="text-muted-foreground">
            <a href="/api/mcp" className="flex items-center gap-1.5">
              <TerminalSquare className="size-4" />
              MCP
            </a>
          </Button>
        </nav>
        <div className="ml-auto flex items-center gap-2">
          <DocSearchDialog />
          <ThemeToggle />
        </div>
      </div>
    </header>
  );
}
