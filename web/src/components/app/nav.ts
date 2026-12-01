import { Bell, CalendarDays, Clock, GraduationCap, Home, LibraryBig, Search } from "lucide-react";

export const NAV = [
  { href: "/", label: "Home", icon: Home },
  { href: "/deadlines/", label: "Deadlines", icon: Clock },
  { href: "/calendar/", label: "Calendar", icon: CalendarDays },
  { href: "/grades/", label: "Grades", icon: GraduationCap },
  { href: "/notifications/", label: "Notifications", icon: Bell },
  { href: "/catalog/", label: "Catalog", icon: LibraryBig },
  { href: "/search/", label: "Search", icon: Search },
];
