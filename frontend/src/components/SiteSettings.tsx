import { useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api, ApiError, type SiteDetail } from "@/lib/api";

const CONFIG_FIELDS = [
  { key: "title", label: "Title", placeholder: "Chat with us" },
  { key: "greeting", label: "Greeting", placeholder: "Hi! How can we help?" },
  { key: "placeholder", label: "Input placeholder", placeholder: "Write a message…" },
  { key: "color", label: "Accent color", placeholder: "#e85d3f" },
] as const;

export function SiteSettings({
  site,
  onSaved,
}: {
  site: SiteDetail;
  onSaved: () => void;
}) {
  const [origins, setOrigins] = useState(
    (site.allowed_origins ?? []).join("\n"),
  );
  const [config, setConfig] = useState<Record<string, string>>(() => {
    const source = (site.widget_config ?? {}) as Record<string, unknown>;
    const initial: Record<string, string> = {};
    for (const field of CONFIG_FIELDS) {
      const value = source[field.key];
      initial[field.key] = typeof value === "string" ? value : "";
    }
    return initial;
  });
  const [saving, setSaving] = useState(false);

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setSaving(true);
    try {
      const originList = origins
        .split(/[\n,]/)
        .map((origin) => origin.trim())
        .filter(Boolean);
      const widgetConfig = Object.fromEntries(
        Object.entries(config).filter(([, value]) => value.trim()),
      );
      await api.updateSite(site.site_id, {
        origins: originList,
        widget_config: Object.keys(widgetConfig).length ? widgetConfig : null,
      });
      toast.success("Site settings saved");
      onSaved();
    } catch (err) {
      toast.error(
        err instanceof ApiError ? err.message : "Could not save site settings",
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div className="space-y-1.5">
        <Label htmlFor="site-origins">Allowed origins</Label>
        <Input
          id="site-origins"
          placeholder="https://example.com, https://www.example.com"
          value={origins}
          onChange={(event) => setOrigins(event.target.value)}
        />
        <p className="text-xs text-muted-foreground">
          Comma-separated. Leave blank to allow any origin.
        </p>
      </div>

      <div className="grid gap-3 sm:grid-cols-2">
        {CONFIG_FIELDS.map((field) => (
          <div key={field.key} className="space-y-1.5">
            <Label htmlFor={`site-config-${field.key}`}>{field.label}</Label>
            <Input
              id={`site-config-${field.key}`}
              placeholder={field.placeholder}
              value={config[field.key] ?? ""}
              onChange={(event) =>
                setConfig((current) => ({
                  ...current,
                  [field.key]: event.target.value,
                }))
              }
            />
          </div>
        ))}
      </div>

      <Button type="submit" disabled={saving}>
        {saving ? "Saving…" : "Save settings"}
      </Button>
    </form>
  );
}
