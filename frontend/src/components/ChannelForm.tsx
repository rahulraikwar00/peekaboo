import { useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api, ApiError } from "@/lib/api";

const FIELDS = [
  {
    name: "token",
    label: "Bot token",
    placeholder: "123456:ABC-DEF…",
    type: "password",
  },
  {
    name: "chat_id",
    label: "Chat ID",
    placeholder: "-100123456789",
    type: "text",
  },
];

export function ChannelForm({
  siteId,
  onAdded,
}: {
  siteId: string;
  onAdded?: () => void;
}) {
  const [values, setValues] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);

  function update(name: string, value: string) {
    setValues((v) => ({ ...v, [name]: value }));
  }

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setSaving(true);
    try {
      const result = await api.addIntegration(siteId, {
        provider: "telegram",
        ...values,
      });
      toast.success("Telegram connected", { description: result.instructions });
      setValues({});
      onAdded?.();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Could not add channel");
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <p className="text-sm text-muted-foreground">
        Create a bot with{" "}
        <a
          className="underline underline-offset-4"
          href="https://t.me/BotFather"
          target="_blank"
          rel="noreferrer"
        >
          @BotFather
        </a>
        , add it to a topics-enabled Telegram group, then paste the bot token
        and that group&apos;s chat ID. Discord and Slack are coming later.
      </p>

      {FIELDS.map((field) => (
        <div key={field.name} className="space-y-1.5">
          <Label htmlFor={field.name}>{field.label}</Label>
          <Input
            id={field.name}
            type={field.type}
            autoComplete="off"
            placeholder={field.placeholder}
            value={values[field.name] ?? ""}
            onChange={(e) => update(field.name, e.target.value)}
          />
        </div>
      ))}

      <Button type="submit" disabled={saving}>
        {saving ? "Saving…" : "Connect Telegram"}
      </Button>
    </form>
  );
}
