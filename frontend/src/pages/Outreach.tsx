import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Send, Copy, Check, Loader2, ChevronDown, MessageSquare } from "lucide-react";
import { PageHeader } from "@/components/ui/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import {
  CHANNEL_LABELS,
  generateOutreachDraft,
  listLeads,
  type Lead,
  type OutreachChannel,
  type OutreachDraft,
} from "@/lib/api";

const CHANNELS: OutreachChannel[] = ["telegram", "whatsapp", "phone", "email"];

export function OutreachPage() {
  const [selectedLead, setSelectedLead] = useState<Lead | null>(null);
  const [channel, setChannel] = useState<OutreachChannel>("telegram");
  const [extraContext, setExtraContext] = useState("");
  const [draft, setDraft] = useState<OutreachDraft | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  // Подгружаем тёплых/горячих лидов С контактами и БЕЗ suppressed.
  // Suppressed-лиды вообще не показываются здесь — нет смысла предлагать
  // написать тем, кого мы решили "не беспокоить".
  const { data: leadsData } = useQuery({
    queryKey: ["leads-for-outreach"],
    queryFn: () =>
      listLeads({
        min_score: 30,
        limit: 100,
        has_contact: true,
        exclude_suppressed: true,
      }),
  });
  const leads = leadsData?.items ?? [];

  const genMut = useMutation({
    mutationFn: () =>
      generateOutreachDraft(
        selectedLead!.id,
        channel,
        extraContext || undefined,
      ),
    onSuccess: (data) => {
      setDraft(data);
      setError(null);
      setCopied(false);
    },
    onError: (e: Error) => {
      setError(e.message);
      setDraft(null);
    },
  });

  const copyToClipboard = async () => {
    if (!draft) return;
    try {
      await navigator.clipboard.writeText(draft.content);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setError("Не удалось скопировать. Выделите текст вручную.");
    }
  };

  return (
    <div>
      <PageHeader
        title="Сообщения"
        description="AI-черновики первого контакта под мессенджер, телефон или email"
      />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Левая колонка: выбор лида + канала */}
        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">1. Выберите лида</CardTitle>
            </CardHeader>
            <CardContent>
              {leads.length === 0 ? (
                <p className="text-sm text-muted-foreground py-4">
                  Нет тёплых/горячих лидов (score ≥ 30). Оцените лидов на странице
                  «Лиды» или найдите новых в «Поиске».
                </p>
              ) : (
                <LeadPicker
                  leads={leads}
                  selected={selectedLead}
                  onSelect={(l) => {
                    setSelectedLead(l);
                    setDraft(null);
                    setError(null);
                  }}
                />
              )}
            </CardContent>
          </Card>

          {selectedLead && (
            <Card>
              <CardHeader>
                <CardTitle className="text-base">2. Канал и контекст</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                <div>
                  <label className="text-xs font-medium text-muted-foreground">
                    Канал
                  </label>
                  <div className="grid grid-cols-2 gap-2 mt-1">
                    {CHANNELS.map((c) => (
                      <button
                        key={c}
                        onClick={() => {
                          setChannel(c);
                          setDraft(null);
                        }}
                        className={cn(
                          "px-3 py-2 rounded-md text-sm border transition-colors",
                          channel === c
                            ? "bg-primary text-primary-foreground border-primary"
                            : "bg-background hover:bg-accent",
                        )}
                      >
                        {CHANNEL_LABELS[c]}
                      </button>
                    ))}
                  </div>
                </div>
                <div>
                  <label className="text-xs font-medium text-muted-foreground">
                    Доп. пожелания (опционально)
                  </label>
                  <Input
                    value={extraContext}
                    onChange={(e) => setExtraContext(e.target.value)}
                    placeholder="например: упор на скорость и мобильность"
                  />
                </div>
                <Button
                  onClick={() => genMut.mutate()}
                  disabled={genMut.isPending}
                  className="w-full"
                >
                  {genMut.isPending ? (
                    <>
                      <Loader2 className="w-4 h-4 animate-spin" />
                      генерация (2-5s)…
                    </>
                  ) : (
                    <>
                      <Send className="w-4 h-4" />
                      сгенерировать черновик
                    </>
                  )}
                </Button>
              </CardContent>
            </Card>
          )}
        </div>

        {/* Правая колонка: результат */}
        <Card>
          <CardHeader>
            <CardTitle className="text-base flex items-center gap-2">
              <MessageSquare className="w-4 h-4" />
              Черновик
            </CardTitle>
          </CardHeader>
          <CardContent>
            {error && (
              <div className="text-sm text-destructive bg-destructive/10 rounded-md p-3 mb-3">
                {error}
              </div>
            )}
            {!draft && !error && (
              <p className="text-sm text-muted-foreground py-8 text-center">
                {selectedLead
                  ? "Нажмите «сгенерировать черновик»"
                  : "Сначала выберите лида слева"}
              </p>
            )}
            {draft && (
              <div>
                <div className="flex items-center gap-2 mb-3">
                  <Badge variant="secondary">{CHANNEL_LABELS[draft.channel]}</Badge>
                  {draft.model && (
                    <Badge variant="outline" className="text-xs">
                      {draft.model}
                    </Badge>
                  )}
                </div>
                <div className="bg-muted/50 rounded-md p-4 text-sm whitespace-pre-wrap font-mono leading-relaxed max-h-[400px] overflow-y-auto">
                  {draft.content}
                </div>
                <Button onClick={copyToClipboard} className="w-full mt-3">
                  {copied ? (
                    <>
                      <Check className="w-4 h-4" />
                      скопировано!
                    </>
                  ) : (
                    <>
                      <Copy className="w-4 h-4" />
                      скопировать в буфер
                    </>
                  )}
                </Button>
                <p className="text-xs text-muted-foreground mt-2 text-center">
                  Вставьте в Telegram/WhatsApp/email вручную. Авто-отправки нет —
                  это намеренно (анти-спам).
                </p>
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

function LeadPicker({
  leads,
  selected,
  onSelect,
}: {
  leads: Lead[];
  selected: Lead | null;
  onSelect: (l: Lead) => void;
}) {
  const [open, setOpen] = useState(false);

  return (
    <div className="relative">
      <button
        onClick={() => setOpen((o) => !o)}
        className="w-full flex items-center justify-between px-3 py-2 border rounded-md text-sm hover:bg-accent"
      >
        {selected ? (
          <span className="flex items-center gap-2">
            <span className="font-medium">{selected.name}</span>
            {selected.fit_score !== null && (
              <Badge
                variant={
                  selected.fit_score >= 60 ? "success" : "warning"
                }
              >
                {selected.fit_score}
              </Badge>
            )}
            <span className="text-xs text-muted-foreground">
              {selected.city}
            </span>
          </span>
        ) : (
          <span className="text-muted-foreground">Выберите из {leads.length} лидов…</span>
        )}
        <ChevronDown className="w-4 h-4 text-muted-foreground" />
      </button>
      {open && (
        <div className="absolute z-10 mt-1 w-full max-h-72 overflow-y-auto bg-card border rounded-md shadow-md">
          {leads.map((l) => (
            <button
              key={l.id}
              onClick={() => {
                onSelect(l);
                setOpen(false);
              }}
              className="block w-full text-left px-3 py-2 text-sm hover:bg-accent border-b last:border-0"
            >
              <div className="flex items-center justify-between">
                <span className="font-medium">{l.name}</span>
                {l.fit_score !== null && (
                  <Badge
                    variant={l.fit_score >= 60 ? "success" : "warning"}
                    className="text-xs"
                  >
                    {l.fit_score}
                  </Badge>
                )}
              </div>
              <div className="text-xs text-muted-foreground">
                {l.niche} · {l.city}
                {l.website ? " · есть сайт" : " · без сайта"}
              </div>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
