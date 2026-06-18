import { PageHeader } from "@/components/ui/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

export function SettingsPage() {
  return (
    <div>
      <PageHeader title="Настройки" description="Ключи, лимиты, источники данных" />
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Конфигурация</CardTitle>
        </CardHeader>
        <CardContent className="text-sm space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-muted-foreground">OpenAI API key</span>
            <Badge variant="secondary">задаётся в .env</Badge>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-muted-foreground">Источник данных</span>
            <Badge variant="secondary">OSM Overpass (бесплатно)</Badge>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-muted-foreground">Дневной лимит контактов</span>
            <Badge variant="secondary">20</Badge>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-muted-foreground">Локализация данных</span>
            <Badge variant="success">РФ (152-ФЗ)</Badge>
          </div>
          <p className="text-xs text-muted-foreground pt-2 border-t">
            UI-редактирование настроек — на этапе 6 (Polish). Пока всё через{" "}
            <code className="bg-muted px-1 py-0.5 rounded">.env</code>.
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
