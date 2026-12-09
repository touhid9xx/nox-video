"use client";

import { Loader2, Sparkles } from "lucide-react";
import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetFooter,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import { useSuggestModel } from "@/lib/hooks/use-assistant";
import type { ModelSuggestion } from "@/lib/schemas/assistant";

type ModelSuggestSheetProps = {
  videoId: string;
  onUse: (suggestion: ModelSuggestion) => void;
};

export function ModelSuggestSheet({ videoId, onUse }: ModelSuggestSheetProps) {
  const [open, setOpen] = useState(false);
  const suggestion = useSuggestModel();

  const handleOpenChange = (next: boolean) => {
    setOpen(next);
    if (next) {
      suggestion.reset();
      suggestion.mutate(videoId);
    }
  };

  const data = suggestion.data;

  return (
    <Sheet open={open} onOpenChange={handleOpenChange}>
      <SheetTrigger asChild>
        <Button variant="outline" className="gap-2" data-testid="assistant-suggest-btn">
          <Sparkles className="size-4" /> Suggest model
        </Button>
      </SheetTrigger>
      <SheetContent
        side="right"
        data-testid="assistant-suggest-sheet"
        className="w-full sm:max-w-md"
      >
        <SheetHeader>
          <SheetTitle className="flex items-center gap-2">
            <Sparkles className="size-4" /> Model suggestion
          </SheetTitle>
          <SheetDescription>
            Advisory only: the LLM never runs inference, and its output is schema-validated
            before it can pre-fill the run form.
          </SheetDescription>
        </SheetHeader>

        <div className="flex-1 space-y-4 overflow-y-auto px-4">
          {suggestion.isPending ? (
            <div className="flex items-center gap-2 text-sm text-muted-foreground">
              <Loader2 className="size-4 animate-spin" /> Asking the model selector…
            </div>
          ) : suggestion.isError ? (
            <div className="space-y-3 text-sm">
              <p className="text-destructive">{suggestion.error.message}</p>
              <Button
                variant="outline"
                size="sm"
                onClick={() => suggestion.mutate(videoId)}
              >
                Retry
              </Button>
            </div>
          ) : data ? (
            <div
              data-testid="assistant-suggestion"
              className="space-y-4 rounded-xl border border-border/70 p-4"
            >
              <div className="flex items-center justify-between gap-2">
                <Badge variant="outline" className="border-primary/40 bg-primary/10 text-primary">
                  {data.model}
                </Badge>
                <span className="text-xs uppercase tracking-widest text-muted-foreground">
                  advisory
                </span>
              </div>
              <dl className="grid grid-cols-2 gap-2 text-sm">
                <dt className="text-muted-foreground">Tile size</dt>
                <dd>{data.tile}</dd>
                <dt className="text-muted-foreground">FP16</dt>
                <dd>{data.fp16 ? "on" : "off"}</dd>
              </dl>
              <p className="text-sm text-muted-foreground">{data.reason}</p>
              <Button
                className="w-full gap-2"
                data-testid="assistant-use-suggestion"
                onClick={() => {
                  onUse(data);
                  setOpen(false);
                }}
              >
                <Sparkles className="size-4" /> Use this
              </Button>
            </div>
          ) : null}
        </div>

        <SheetFooter>
          <p className="text-xs text-muted-foreground">
            Validated against ModelSuggestion · temperature 0
          </p>
        </SheetFooter>
      </SheetContent>
    </Sheet>
  );
}
