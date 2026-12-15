import {
  BookOpenIcon,
  CreditCardIcon,
  GraduationCapIcon,
  LayoutDashboardIcon,
  type LucideIcon,
  MessageSquareTextIcon,
  UsersIcon,
} from "lucide-react";

export type NavItem = { href: string; label: string; icon: LucideIcon };

export const ADMIN_NAV: { label: string; items: NavItem[] }[] = [
  {
    label: "Overview",
    items: [{ href: "/admin", label: "Dashboard", icon: LayoutDashboardIcon }],
  },
  {
    label: "Institute",
    items: [
      { href: "/admin/courses", label: "Courses", icon: BookOpenIcon },
      { href: "/admin/students", label: "Students", icon: UsersIcon },
      { href: "/admin/enrollments", label: "Enrollments", icon: GraduationCapIcon },
    ],
  },
  {
    label: "Business",
    items: [
      { href: "/admin/payments", label: "Payments", icon: CreditCardIcon },
      { href: "/admin/inquiries", label: "Inquiries", icon: MessageSquareTextIcon },
    ],
  },
];

export const isActivePath = (pathname: string, href: string) =>
  href === "/admin" ? pathname === "/admin" : pathname === href || pathname.startsWith(`${href}/`);
