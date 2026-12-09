import { ArrowUpRight, Film, Gauge, Layers, Sparkles } from "lucide-react";

import { HeroReveal } from "@/components/hero-reveal";
import { ThemeToggle } from "@/components/theme-toggle";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";

const MODELS = ["Real-ESRGAN", "EDVR", "SwinIR", "FlashVSR"] as const;

export default function Home() {
  return (
    <main data-testid="hero" className="relative flex min-h-dvh flex-col overflow-hidden">
      <div aria-hidden className="hero-glow pointer-events-none absolute inset-0 -z-10" />

      <header className="mx-auto flex w-full max-w-6xl items-center justify-between px-6 py-6">
        <div className="flex items-center gap-2 font-semibold tracking-tight">
          <span className="grid size-8 place-items-center rounded-lg bg-primary text-primary-foreground">
            <Layers className="size-4" />
          </span>
          VSR Platform
        </div>
        <ThemeToggle />
      </header>

      <section className="mx-auto flex w-full max-w-6xl flex-1 flex-col items-start justify-center gap-8 px-6 py-16">
        <HeroReveal>
          <Badge variant="secondary" className="gap-1">
            <Sparkles className="size-3" /> Pre-trained inference · 6 GB VRAM
          </Badge>
        </HeroReveal>

        <HeroReveal delay={0.05}>
          <h1 className="max-w-3xl text-4xl font-semibold leading-tight tracking-tight sm:text-6xl">
            Upscale video with <span className="text-gradient">super-resolution</span> models,
            then compare quality and cost.
          </h1>
        </HeroReveal>

        <HeroReveal delay={0.1}>
          <p className="max-w-2xl text-lg text-muted-foreground">
            Real-ESRGAN, EDVR and SwinIR run on a serialized GPU worker. A/B the same clip, watch
            PSNR/SSIM, VRAM peak and latency, and let an advisory LLM pick the next model.
          </p>
        </HeroReveal>

        <HeroReveal delay={0.15}>
          <div className="flex flex-wrap gap-3">
            <Button size="lg" className="gap-2">
              Start a job <ArrowUpRight className="size-4" />
            </Button>
            <Button size="lg" variant="outline" className="gap-2">
              View dashboard <Gauge className="size-4" />
            </Button>
          </div>
        </HeroReveal>

        <HeroReveal delay={0.2}>
          <div className="flex flex-wrap gap-2 pt-4">
            {MODELS.map((model) => (
              <Badge key={model} variant="outline" className="gap-1">
                <Film className="size-3" />
                {model}
              </Badge>
            ))}
          </div>
        </HeroReveal>
      </section>
    </main>
  );
}
