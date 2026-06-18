import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Trash2, ChevronDown, ScanLine, Loader2, Globe, Sparkles, Star, Layers, Ban } from "lucide-react";
import { PageHeader } from "@/components/ui/page-header";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import {
  auditLead,
  AUDIT_CATEGORY_LABEL,
  bulkScore,
  deleteLead,
  LEAD_STATUSES,
  listLeads,
  scoreLead,
  suppressLead,
  updateLeadStatus,
  type AuditCategory,
  type Lead,
  type LeadStatus,
  type WebsiteAudit,
} from "@/lib/api";

const STATUS_VARIANT: Record<LeadStatus, "default" | "secondary" | "success" | "warning" | "destructive"> = {
  найден: "secondary",
  подходит: "default",
  написали: "default",
  ответил: "success",
  "нужен демо-сайт": "warning",
  клиент: "success",
  отказ: "destructive",
};

export function LeadsPage() {
  const [city, setCity] = useState("");
  const [onlyNoSite, setOnlyNoSite] = useState(false);
  const [onlyWithContact, setOnlyWithContact] = useState(false);
  const queryClient = useQueryClient();

  const { data, isLoading } = useQuery({
    queryKey: ["leads", { city, onlyNoSite, onlyWithContact }],
    queryFn: () =>
      listLeads({
        city: city || null,
        has_website: onlyNoSite ? false : null,
        has_contact: onlyWithContact ? true : null,
        limit: 200,
      }),
  });

  const statusMut = useMutation({
    mutationFn: ({ lead, status }: { lead: Lead; status: LeadStatus }) =>
      updateLeadStatus(lead.id, status),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["leads"] }),
  });

  const deleteMut = useMutation({
    mutationFn: (id: number) => deleteLead(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["leads"] }),
  });

  const suppressMut = useMutation({
    mutationFn: (id: number) => suppressLead(id, "opt-out"),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["leads"] });
      queryClient.invalidateQueries({ queryKey: ["stats"] });
    },
  });

  const bulkScoreMut = useMutation({
    mutationFn: () => bulkScore(false, 50),
    onSuccess: (data) => {
      setBulkMsg(`Оценено: ${data.scored}, ошибок: ${data.errors}`);
      queryClient.invalidateQueries({ queryKey: ["leads"] });
      queryClient.invalidateQueries({ queryKey: ["stats"] });
    },
    onError: (e: Error) => setBulkMsg(`Ошибка: ${e.message}`),
  });

  const [bulkMsg, setBulkMsg] = useState<string | null>(null);

  const leads = data?.items ?? [];

  return (
    <div>
      <PageHeader
        title="Лиды"
        description={`${data?.total ?? 0} в базе · кликайте по статусу, чтобы двигать по воронке`}
        action={
          <Button
            variant="outline"
            onClick={() => bulkScoreMut.mutate()}
            disabled={bulkScoreMut.isPending}
            title="Оценить всех лидов без fit-score (быстро, без AI)"
          >
            {bulkScoreMut.isPending ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Layers className="w-4 h-4" />
            )}
            оценить всех
          </Button>
        }
      />
      {bulkMsg && (
        <div className="mb-4 text-sm bg-primary/5 border border-primary/20 rounded-md p-2">
          {bulkMsg}
        </div>
      )}

      <Card className="mb-4">
        <CardContent className="p-4 flex gap-3 items-end flex-wrap">
          <div className="flex-1 min-w-[200px]">
            <label className="text-xs font-medium text-muted-foreground">Город</label>
            <Input
              value={city}
              onChange={(e) => setCity(e.target.value)}
              placeholder="фильтр по городу…"
            />
          </div>
          <label className="flex items-center gap-2 text-sm cursor-pointer h-9">
            <input
              type="checkbox"
              checked={onlyNoSite}
              onChange={(e) => setOnlyNoSite(e.target.checked)}
              className="w-4 h-4"
            />
            только без сайта
          </label>
          <label className="flex items-center gap-2 text-sm cursor-pointer h-9">
            <input
              type="checkbox"
              checked={onlyWithContact}
              onChange={(e) => setOnlyWithContact(e.target.checked)}
              className="w-4 h-4"
            />
            только с контактами
          </label>
        </CardContent>
      </Card>

      <Card>
        <CardContent className="p-0">
          {isLoading ? (
            <p className="p-8 text-center text-muted-foreground">Загрузка…</p>
          ) : leads.length === 0 ? (
            <p className="p-8 text-center text-muted-foreground">
              Лидов пока нет. Найдите их на странице «Поиск».
            </p>
          ) : (
            <div className="divide-y">
              {leads.map((lead) => (
                <LeadRow
                  key={lead.id}
                  lead={lead}
                  onStatus={(s) => statusMut.mutate({ lead, status: s })}
                  onDelete={() => deleteMut.mutate(lead.id)}
                  onSuppress={() => suppressMut.mutate(lead.id)}
                />
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

function LeadRow({
  lead,
  onStatus,
  onDelete,
  onSuppress,
}: {
  lead: Lead;
  onStatus: (s: LeadStatus) => void;
  onDelete: () => void;
  onSuppress: () => void;
}) {
  const [open, setOpen] = useState(false);
  const [audit, setAudit] = useState<WebsiteAudit | null>(null);
  const [auditMsg, setAuditMsg] = useState<string | null>(null);
  const queryClient = useQueryClient();

  const auditMut = useMutation({
    mutationFn: () => auditLead(lead.id, false),
    onSuccess: (data) => {
      setAudit(data.audit);
      setAuditMsg(data.message);
      queryClient.invalidateQueries({ queryKey: ["leads"] });
    },
    onError: (e: Error) => setAuditMsg(`Ошибка: ${e.message}`),
  });

  const scoreMut = useMutation({
    mutationFn: () => scoreLead(lead.id, true),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["leads"] });
      queryClient.invalidateQueries({ queryKey: ["stats"] });
    },
  });

  return (
    <div className="p-4 hover:bg-accent/30">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2 flex-wrap">
            <span className="font-medium">{lead.name}</span>
            {lead.niche && <Badge variant="outline">{lead.niche}</Badge>}
            <Badge variant={STATUS_VARIANT[lead.status]}>{lead.status}</Badge>
            {lead.fit_score !== null && (
              <Badge variant={lead.fit_score >= 60 ? "success" : lead.fit_score >= 30 ? "warning" : "secondary"}>
                <Star className="w-3 h-3 mr-1 inline" />
                {lead.fit_score}
                <span className="ml-1 opacity-70">
                  {lead.fit_score >= 60 ? "горячий" : lead.fit_score >= 30 ? "тёплый" : "холодный"}
                </span>
              </Badge>
            )}
            {audit && (
              <Badge variant={AUDIT_VARIANT[audit.category]}>
                сайт: {AUDIT_CATEGORY_LABEL[audit.category]}
              </Badge>
            )}
          </div>
          <div className="text-xs text-muted-foreground mt-1 space-x-3">
            {lead.city && <span>{lead.city}</span>}
            {lead.website ? (
              <a
                href={lead.website}
                target="_blank"
                rel="noopener noreferrer"
                className="text-primary hover:underline inline-flex items-center gap-0.5"
              >
                <Globe className="w-3 h-3" />
                {lead.website.replace(/^https?:\/\//, "").slice(0, 40)}
              </a>
            ) : (
              <span className="text-destructive">нет сайта</span>
            )}
          </div>

          {/* Контакты для связи — заметный блок */}
          {(lead.phone || lead.email || Object.keys(lead.social_links).length > 0) && (
            <div className="flex flex-wrap gap-1.5 mt-2">
              {lead.phone && (
                <Badge variant="outline" className="text-xs gap-1">
                  ☎ {lead.phone}
                </Badge>
              )}
              {lead.email && (
                <Badge variant="outline" className="text-xs gap-1">
                  ✉ {lead.email}
                </Badge>
              )}
              {Object.entries(lead.social_links).map(([k, v]) => (
                <Badge key={k} variant="outline" className="text-xs gap-1">
                  {k}: {v.replace(/^https?:\/\//, "").slice(0, 25)}
                </Badge>
              ))}
            </div>
          )}
          {!lead.phone && !lead.email && Object.keys(lead.social_links).length === 0 && (
            <div className="text-xs text-amber-600 mt-2 italic">
              ⚠ нет контактов для связи
            </div>
          )}

          {/* Детали аудита */}
          {audit && (
            <div className="mt-2 text-xs bg-muted/50 rounded-md p-2 space-y-0.5">
              <div className="flex flex-wrap gap-x-4 gap-y-0.5 text-muted-foreground">
                {audit.http_status !== null && <span>HTTP {audit.http_status}</span>}
                <span>{audit.https_ok ? "✓ HTTPS" : "✗ нет HTTPS"}</span>
                <span>{audit.viewport_present ? "✓ viewport" : "✗ нет viewport"}</span>
                {audit.generator && <span>builder: {audit.generator}</span>}
                {audit.copyright_year && <span>© {audit.copyright_year}</span>}
                {audit.lighthouse_perf !== null && (
                  <span>perf: {audit.lighthouse_perf}/100</span>
                )}
                {audit.lighthouse_a11y !== null && (
                  <span>a11y: {audit.lighthouse_a11y}/100</span>
                )}
              </div>
              {audit.notes && (
                <div className="text-muted-foreground italic">{audit.notes}</div>
              )}
            </div>
          )}
          {auditMsg && !audit && (
            <p className="text-xs text-destructive mt-2">{auditMsg}</p>
          )}
          {lead.fit_reason && (() => {
            const isCold = lead.fit_score !== null && lead.fit_score < 30;
            return (
              <div
                className={
                  "mt-2 text-xs border rounded-md p-2 text-foreground " +
                  (isCold
                    ? "bg-muted/50 border-border"
                    : "bg-primary/5 border-primary/20")
                }
              >
                <span className={isCold ? "font-medium text-muted-foreground" : "font-medium text-primary"}>
                  {isCold ? "оценка: " : "почему нужен сайт: "}
                </span>
                {lead.fit_reason}
              </div>
            );
          })()}
        </div>
        <div className="flex items-center gap-1">
          <Button
            size="sm"
            variant="default"
            onClick={() => scoreMut.mutate()}
            disabled={scoreMut.isPending}
            title="Оценить лида и сгенерировать объяснение (через AI)"
          >
            {scoreMut.isPending ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Sparkles className="w-4 h-4" />
            )}
            оценить
          </Button>
          <Button
            size="sm"
            variant="outline"
            onClick={() => auditMut.mutate()}
            disabled={auditMut.isPending}
            title="Проверить сайт"
          >
            {auditMut.isPending ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <ScanLine className="w-4 h-4" />
            )}
            {audit ? " re-audit" : "аудит"}
          </Button>
          <div className="relative">
            <Button size="sm" variant="outline" onClick={() => setOpen((o) => !o)}>
              статус <ChevronDown className="w-3 h-3" />
            </Button>
            {open && (
              <div className="absolute right-0 mt-1 z-10 bg-card border rounded-md shadow-md py-1 min-w-[160px]">
                {LEAD_STATUSES.map((s) => (
                  <button
                    key={s}
                    onClick={() => {
                      onStatus(s);
                      setOpen(false);
                    }}
                    className="block w-full text-left px-3 py-1.5 text-sm hover:bg-accent"
                  >
                    {s}
                  </button>
                ))}
              </div>
            )}
          </div>
          <Button size="icon" variant="ghost" onClick={onDelete} title="Удалить">
            <Trash2 className="w-4 h-4 text-destructive" />
          </Button>
          <Button
            size="icon"
            variant="ghost"
            onClick={() => {
              if (confirm("Добавить в suppression (не беспокоить)?")) onSuppress();
            }}
            title="Не беспокоить (suppression)"
          >
            <Ban className="w-4 h-4 text-muted-foreground" />
          </Button>
        </div>
      </div>
    </div>
  );
}

const AUDIT_VARIANT: Record<AuditCategory, "success" | "warning" | "destructive" | "secondary"> = {
  no_site: "destructive",
  dead: "destructive",
  parked: "destructive",
  social_only: "warning",
  outdated: "warning",
  ok: "success",
};
