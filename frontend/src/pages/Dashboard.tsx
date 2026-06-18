import { useQuery } from "@tanstack/react-query";
import { Flame, Thermometer, Snowflake, HelpCircle, Users, Ban, Plus } from "lucide-react";
import { Link } from "react-router-dom";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { PageHeader } from "@/components/ui/page-header";
import { getStats, LEAD_STATUSES, type Stats } from "@/lib/api";

const STATUS_LABEL: Record<string, string> = Object.fromEntries(
  LEAD_STATUSES.map((s) => [s, s]),
);

export function DashboardPage() {
  const { data: stats, isLoading } = useQuery<Stats>({
    queryKey: ["stats"],
    queryFn: getStats,
    refetchInterval: 15000,
  });

  const tier = stats?.by_tier ?? { hot: 0, warm: 0, cold: 0, unscored: 0 };
  const byStatus = stats?.by_status ?? {};
  const dailyCap = stats?.daily_cap ?? 20;
  const todayDrafts = stats?.today_drafts ?? 0;

  return (
    <div>
      <PageHeader
        title="Дашборд"
        description="Обзор воронки и быстрый доступ к функциям"
        action={
          <Link to="/search">
            <Button>
              <Plus className="w-4 h-4" />
              искать бизнесы
            </Button>
          </Link>
        }
      />

      {/* Карточки верхнего уровня */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
        <StatCard
          title="Всего лидов"
          value={stats?.total}
          subtitle={`${stats?.today_leads ?? 0} сегодня`}
          icon={<Users className="w-5 h-5" />}
          loading={isLoading}
        />
        <StatCard
          title="Горячие"
          value={tier.hot}
          subtitle="score ≥ 60"
          icon={<Flame className="w-5 h-5 text-red-500" />}
          loading={isLoading}
          accent="success"
        />
        <StatCard
          title="Тёплые"
          value={tier.warm}
          subtitle="score 30-59"
          icon={<Thermometer className="w-5 h-5 text-amber-500" />}
          loading={isLoading}
          accent="warning"
        />
        <StatCard
          title="Холодные"
          value={tier.cold}
          subtitle="score < 30"
          icon={<Snowflake className="w-5 h-5 text-blue-400" />}
          loading={isLoading}
        />
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {/* Воронка по статусам */}
        <Card className="md:col-span-2">
          <CardHeader>
            <CardTitle className="text-base">Воронка по статусам</CardTitle>
          </CardHeader>
          <CardContent>
            {isLoading ? (
              <p className="text-sm text-muted-foreground">Загрузка…</p>
            ) : stats?.total === 0 ? (
              <p className="text-sm text-muted-foreground py-4">
                Лидов пока нет.{" "}
                <Link to="/search" className="text-primary hover:underline">
                  Найдите первых →
                </Link>
              </p>
            ) : (
              <div className="space-y-2">
                {LEAD_STATUSES.map((status) => {
                  const count = byStatus[status] ?? 0;
                  const pct = stats?.total ? Math.round((count / stats.total) * 100) : 0;
                  return (
                    <div key={status} className="flex items-center gap-3">
                      <div className="w-32 text-sm">{STATUS_LABEL[status]}</div>
                      <div className="flex-1 h-6 bg-muted rounded-md overflow-hidden">
                        <div
                          className="h-full bg-primary/70 transition-all"
                          style={{ width: `${Math.max(pct, count > 0 ? 8 : 0)}%` }}
                        />
                      </div>
                      <div className="w-12 text-right text-sm font-medium tabular-nums">
                        {count}
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </CardContent>
        </Card>

        {/* Боковая колонка */}
        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">Сегодня</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-sm">
              <div className="flex justify-between">
                <span className="text-muted-foreground">Найдено лидов</span>
                <span className="font-medium">{stats?.today_leads ?? 0}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-foreground">Черновиков</span>
                <span className="font-medium">
                  {todayDrafts} / {dailyCap}
                </span>
              </div>
              <div className="flex items-center justify-between pt-2 border-t">
                <span className="text-muted-foreground flex items-center gap-1">
                  <Ban className="w-3 h-3" /> в suppression
                </span>
                <span className="font-medium">{stats?.suppressed ?? 0}</span>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base flex items-center gap-2">
                <HelpCircle className="w-4 h-4" />
                {tier.unscored} не оценено
              </CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-xs text-muted-foreground mb-3">
                Лиды без fit-score. Оцените их, чтобы отсортировать по приоритету.
              </p>
              <Link to="/leads">
                <Button size="sm" variant="outline" className="w-full">
                  к лидам →
                </Button>
              </Link>
            </CardContent>
          </Card>

          <Card className="bg-muted/30">
            <CardContent className="p-4 text-xs text-muted-foreground space-y-1">
              <div className="font-medium text-foreground mb-1">Подсказка</div>
              <p>
                На странице «Лиды» нажмите <Badge variant="secondary">оценить всех</Badge>,
                чтобы batch-оценить неп оцененных лидов.
              </p>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}

function StatCard({
  title,
  value,
  subtitle,
  icon,
  loading,
  accent,
}: {
  title: string;
  value: number | undefined;
  subtitle: string;
  icon: React.ReactNode;
  loading: boolean;
  accent?: "success" | "warning";
}) {
  return (
    <Card>
      <CardContent className="p-4">
        <div className="flex items-center justify-between mb-1">
          <span className="text-xs font-medium text-muted-foreground">{title}</span>
          {icon}
        </div>
        <div
          className={
            "text-2xl font-bold tabular-nums " +
            (accent === "success" ? "text-green-600" : accent === "warning" ? "text-amber-600" : "")
          }
        >
          {loading ? "—" : value ?? 0}
        </div>
        <div className="text-xs text-muted-foreground mt-0.5">{subtitle}</div>
      </CardContent>
    </Card>
  );
}
