import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Search as SearchIcon, Globe, GlobeLock, ExternalLink, Plus, Check } from "lucide-react";
import { PageHeader } from "@/components/ui/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { addLead, searchPlaces, type Place } from "@/lib/api";

type WebsiteFilter = "all" | "no_site" | "has_site";

const NICHE_SUGGESTIONS = [
  "стоматологии",
  "кафе",
  "рестораны",
  "салоны красоты",
  "барбершопы",
  "автосервисы",
  "аптеки",
  "ветклиника",
  "отели",
  "фитнес",
];

export function SearchPage() {
  const [niche, setNiche] = useState("");
  const [city, setCity] = useState("");
  const [filter, setFilter] = useState<WebsiteFilter>("no_site");
  const [onlyWithContact, setOnlyWithContact] = useState(true);
  const [results, setResults] = useState<Place[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [addedIds, setAddedIds] = useState<Set<string>>(new Set());

  const queryClient = useQueryClient();

  const searchMut = useMutation({
    mutationFn: async () => {
      setError(null);
      const hasWebsite =
        filter === "no_site" ? false : filter === "has_site" ? true : null;
      return searchPlaces({
        niche,
        city,
        has_website: hasWebsite,
        has_contact: onlyWithContact ? true : null,
        limit: 50,
      });
    },
    onSuccess: (data) => {
      setResults(data.results);
      if (data.results.length === 0) {
        setError("Ничего не найдено. Попробуйте другую нишу или город.");
      }
    },
    onError: (e: Error) => setError(e.message),
  });

  const addMut = useMutation({
    mutationFn: (place: Place) => addLead(place),
    onSuccess: (_data, place) => {
      // помечаем как добавленного (по external_id или имени)
      const key = place.external_id ?? place.name;
      setAddedIds((s) => new Set(s).add(key));
      // инвалидируем кэш списка лидов
      queryClient.invalidateQueries({ queryKey: ["leads"] });
    },
    onError: (e: Error) => setError(e.message),
  });

  const onSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!niche.trim() || !city.trim()) return;
    setResults(null);
    setAddedIds(new Set());
    searchMut.mutate();
  };

  return (
    <div>
      <PageHeader
        title="Поиск бизнесов"
        description="Найдите локальные бизнесы по городу и нише (источник: OSM Overpass, бесплатно)"
      />

      <Card className="mb-6">
        <CardHeader>
          <CardTitle className="text-base">Параметры поиска</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={onSubmit} className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              <div>
                <label className="text-xs font-medium text-muted-foreground">
                  Ниша
                </label>
                <Input
                  value={niche}
                  onChange={(e) => setNiche(e.target.value)}
                  placeholder="стоматологии, кафе, салоны…"
                  list="niche-suggestions"
                />
                <datalist id="niche-suggestions">
                  {NICHE_SUGGESTIONS.map((s) => (
                    <option key={s} value={s} />
                  ))}
                </datalist>
              </div>
              <div>
                <label className="text-xs font-medium text-muted-foreground">
                  Город
                </label>
                <Input
                  value={city}
                  onChange={(e) => setCity(e.target.value)}
                  placeholder="Казань"
                />
              </div>
              <div>
                <label className="text-xs font-medium text-muted-foreground">
                  Фильтр по сайту
                </label>
                <div className="flex gap-1 h-9">
                  {([
                    ["no_site", "Без сайта"],
                    ["all", "Все"],
                    ["has_site", "С сайтом"],
                  ] as const).map(([val, label]) => (
                    <button
                      key={val}
                      type="button"
                      onClick={() => setFilter(val)}
                      className={cn(
                        "px-3 rounded-md text-xs font-medium border transition-colors",
                        filter === val
                          ? "bg-primary text-primary-foreground border-primary"
                          : "bg-background hover:bg-accent",
                      )}
                    >
                      {label}
                    </button>
                  ))}
                </div>
              </div>
            </div>
            <label className="flex items-center gap-2 text-sm cursor-pointer select-none">
              <input
                type="checkbox"
                checked={onlyWithContact}
                onChange={(e) => setOnlyWithContact(e.target.checked)}
                className="w-4 h-4"
              />
              только с контактами (телефон / email / соцсети)
              <span className="text-xs text-muted-foreground">
                — иначе лид бесполезен для связи
              </span>
            </label>
            <Button type="submit" disabled={searchMut.isPending || !niche || !city}>
              <SearchIcon className="w-4 h-4" />
              {searchMut.isPending ? "Поиск…" : "Искать"}
            </Button>
          </form>

          {error && (
            <div className="mt-4 text-sm text-destructive bg-destructive/10 rounded-md p-3">
              {error}
            </div>
          )}
        </CardContent>
      </Card>

      {results && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">
              Результаты{" "}
              <Badge variant="secondary" className="ml-1">
                {results.length}
              </Badge>
            </CardTitle>
          </CardHeader>
          <CardContent>
            {results.length === 0 ? (
              <p className="text-sm text-muted-foreground py-8 text-center">
                Нет результатов. Попробуйте другую нишу/город или снимите фильтр.
              </p>
            ) : (
              <div className="space-y-2">
                {results.map((p, i) => {
                  const key = p.external_id ?? `${p.name}-${i}`;
                  const isAdded = addedIds.has(key);
                  return <PlaceRow key={key} place={p} added={isAdded} onAdd={() => addMut.mutate(p)} adding={addMut.isPending} />;
                })}
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}

function PlaceRow({
  place,
  added,
  onAdd,
  adding,
}: {
  place: Place;
  added: boolean;
  onAdd: () => void;
  adding: boolean;
}) {
  return (
    <div className="flex items-start justify-between gap-3 p-3 rounded-md border hover:bg-accent/40 transition-colors">
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2 flex-wrap">
          <span className="font-medium truncate">{place.name}</span>
          {place.niche && (
            <Badge variant="outline" className="text-xs">
              {place.niche}
            </Badge>
          )}
          {place.has_website ? (
            <Badge variant="secondary" className="text-xs">
              <Globe className="w-3 h-3 mr-1" /> есть сайт
            </Badge>
          ) : place.has_social_only ? (
            <Badge variant="warning" className="text-xs">
              <GlobeLock className="w-3 h-3 mr-1" /> только соцсети
            </Badge>
          ) : (
            <Badge variant="destructive" className="text-xs">
              <GlobeLock className="w-3 h-3 mr-1" /> нет сайта
            </Badge>
          )}
        </div>
        <div className="text-xs text-muted-foreground mt-1 space-x-3">
          {place.address && <span>{place.address}</span>}
          {place.phone && <span>☎ {place.phone}</span>}
          {place.website && (
            <a
              href={place.website}
              target="_blank"
              rel="noopener noreferrer"
              className="text-primary hover:underline inline-flex items-center gap-0.5"
            >
              {place.website.replace(/^https?:\/\//, "").slice(0, 40)}
              <ExternalLink className="w-3 h-3" />
            </a>
          )}
          {Object.keys(place.social_links).length > 0 && (
            <span>social: {Object.keys(place.social_links).join(", ")}</span>
          )}
        </div>
        {!place.has_contact && (
          <div className="text-xs text-amber-600 mt-1 italic">
            ⚠ нет контактов для связи
          </div>
        )}
      </div>
      <Button
        size="sm"
        variant={added ? "secondary" : "default"}
        onClick={onAdd}
        disabled={added || adding}
      >
        {added ? (
          <>
            <Check className="w-4 h-4" /> в лиды
          </>
        ) : (
          <>
            <Plus className="w-4 h-4" /> в лиды
          </>
        )}
      </Button>
    </div>
  );
}
