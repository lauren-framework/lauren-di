"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { BookOpen, Menu, TerminalSquare } from "lucide-react";
import { SITE } from "@/site.config";
import { Button } from "@/components/ui/button";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import { DocsSidebar, type SidebarSection } from "@/components/site/docs-sidebar";

export interface MobileNavLink {
  href: string;
  label: string;
}

/** Hamburger menu with the primary links; visible below the md breakpoint. */
export function MobileNav({ links }: { links: MobileNavLink[] }) {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  // Close the drawer when the route changes. Adjusting state during render is
  // React's documented replacement for a `useEffect(() => setOpen(false))`,
  // which the lint rule rejects: an effect fires *after* paint, so the drawer
  // would paint once on the new page before closing, and the extra commit it
  // schedules is the cascading render. Comparing against the previous pathname
  // closes it in the same render pass.
  const [prevPathname, setPrevPathname] = useState(pathname);
  if (prevPathname !== pathname) {
    setPrevPathname(pathname);
    setOpen(false);
  }

  return (
    <Sheet open={open} onOpenChange={setOpen}>
      <SheetTrigger asChild>
        <Button
          variant="ghost"
          size="icon"
          className="md:hidden"
          aria-label="Open navigation menu"
        >
          <Menu className="size-5" />
        </Button>
      </SheetTrigger>
      <SheetContent side="left" className="w-72 max-w-[85vw] gap-0">
        <SheetHeader>
          <SheetTitle>{SITE.name}</SheetTitle>
          <SheetDescription className="sr-only">Site navigation</SheetDescription>
        </SheetHeader>
        <nav aria-label="Mobile main" className="flex flex-col gap-1 px-4 pb-4">
          {links.map((link) => (
            <Link
              key={link.href}
              href={link.href}
              aria-current={
                link.href === "/docs" &&
                (pathname === "/docs" || pathname.startsWith("/docs/"))
                  ? "page"
                  : undefined
              }
              className="hover:bg-accent pointer-coarse:min-h-11 flex items-center rounded-md px-3 py-2.5 text-base font-medium"
            >
              {link.label}
            </Link>
          ))}
          <a
            href="/api/mcp"
            className="hover:bg-accent pointer-coarse:min-h-11 flex items-center gap-2 rounded-md px-3 py-2.5 text-base font-medium"
          >
            <TerminalSquare className="size-4" />
            MCP
          </a>
        </nav>
      </SheetContent>
    </Sheet>
  );
}

/** "Browse docs" drawer holding the docs sidebar; visible below the lg breakpoint. */
export function MobileDocsNav(props: {
  sections: SidebarSection[];
  version: string;
  slugsByVersion: Record<string, string[]>;
}) {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const [prevPathname, setPrevPathname] = useState(pathname);
  if (prevPathname !== pathname) {
    setPrevPathname(pathname);
    setOpen(false);
  }

  return (
    <div className="lg:hidden">
      <Sheet open={open} onOpenChange={setOpen}>
        <SheetTrigger asChild>
          <Button variant="outline" size="sm" className="w-full justify-start gap-2">
            <BookOpen className="size-4" />
            Browse documentation
          </Button>
        </SheetTrigger>
        <SheetContent side="left" className="w-80 max-w-[90vw] gap-0">
          <SheetHeader>
            <SheetTitle>Documentation</SheetTitle>
            <SheetDescription className="sr-only">
              Pages and version switcher
            </SheetDescription>
          </SheetHeader>
          <div className="min-h-0 flex-1 overflow-y-auto px-4 pb-6">
            <DocsSidebar {...props} mobile />
          </div>
        </SheetContent>
      </Sheet>
    </div>
  );
}
