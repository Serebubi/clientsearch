import { Link, NavLink, Route, Routes } from "react-router-dom";
import { LayoutDashboard, Search, Users, Send, Settings } from "lucide-react";
import { cn } from "@/lib/utils";
import { DashboardPage } from "@/pages/Dashboard";
import { SearchPage } from "@/pages/Search";
import { LeadsPage } from "@/pages/Leads";
import { OutreachPage } from "@/pages/Outreach";
import { SettingsPage } from "@/pages/Settings";

const navItems = [
  { to: "/", label: "Дашборд", icon: LayoutDashboard, end: true },
  { to: "/search", label: "Поиск", icon: Search, end: false },
  { to: "/leads", label: "Лиды", icon: Users, end: false },
  { to: "/outreach", label: "Сообщения", icon: Send, end: false },
  { to: "/settings", label: "Настройки", icon: Settings, end: false },
];

export default function App() {
  return (
    <div className="min-h-screen flex bg-background">
      <aside className="w-60 border-r bg-card flex flex-col">
        <Link to="/" className="px-5 py-5 border-b">
          <div className="font-bold text-lg tracking-tight">clientsearch</div>
          <div className="text-xs text-muted-foreground">поиск клиентов на сайты</div>
        </Link>
        <nav className="flex-1 px-2 py-3 space-y-1">
          {navItems.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                cn(
                  "flex items-center gap-3 px-3 py-2 rounded-md text-sm font-medium transition-colors",
                  isActive
                    ? "bg-primary text-primary-foreground"
                    : "text-muted-foreground hover:bg-accent hover:text-accent-foreground",
                )
              }
            >
              <Icon className="w-4 h-4" />
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="px-4 py-3 text-xs text-muted-foreground border-t">
          MVP · данные в РФ
        </div>
      </aside>

      <main className="flex-1 overflow-auto">
        <div className="p-8 max-w-7xl mx-auto">
          <Routes>
            <Route path="/" element={<DashboardPage />} />
            <Route path="/search" element={<SearchPage />} />
            <Route path="/leads" element={<LeadsPage />} />
            <Route path="/outreach" element={<OutreachPage />} />
            <Route path="/settings" element={<SettingsPage />} />
          </Routes>
        </div>
      </main>
    </div>
  );
}
