"use client";

import { FileVideo, Loader2, UploadCloud } from "lucide-react";
import { useRouter } from "next/navigation";
import { useCallback, useState } from "react";
import { useDropzone, type FileRejection } from "react-dropzone";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { uploadVideoFormSchema } from "@/lib/schemas/videos";
import { cn } from "@/lib/utils";

const MODEL_OPTIONS = [
  { value: "real_esrgan", label: "Real-ESRGAN (x4, fast)" },
  { value: "edvr", label: "EDVR (x4, detail)" },
  { value: "swinir", label: "SwinIR (x4, quality)" },
] as const;

export default function NewVideoPage() {
  const router = useRouter();
  const [file, setFile] = useState<File | null>(null);
  const [model, setModel] = useState<string>("real_esrgan");
  const [rejection, setRejection] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const onDrop = useCallback((accepted: File[]) => {
    setRejection(null);
    setFile(accepted[0] ?? null);
  }, []);

  const onDropRejected = useCallback((rejections: FileRejection[]) => {
    setRejection(rejections[0]?.errors[0]?.message ?? "File rejected");
  }, []);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    onDropRejected,
    accept: {
      "video/mp4": [".mp4"],
      "video/x-matroska": [".mkv"],
      "video/quicktime": [".mov"],
    },
    maxFiles: 1,
    maxSize: 500 * 1024 * 1024,
  });

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const parsed = uploadVideoFormSchema.safeParse({ file, model_name: model });
    if (!parsed.success) {
      toast.error(parsed.error.issues[0]?.message ?? "Invalid form");
      return;
    }
    setSubmitting(true);
    // The real upload API lands in BACKEND-B4; simulate the round-trip for F3.
    await new Promise((resolve) => setTimeout(resolve, 400));
    toast.success(`${parsed.data.file.name} queued for upload (mock)`);
    setSubmitting(false);
    setFile(null);
    router.push("/dashboard/videos");
  }

  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Upload video</h1>
        <p className="text-sm text-muted-foreground">
          mp4 / mkv / mov · max 500 MB · max 60 s. The backend validates magic bytes after
          upload (BACKEND-B4).
        </p>
      </div>

      <form onSubmit={handleSubmit} className="glass space-y-6 rounded-xl p-6">
        <div
          {...getRootProps()}
          data-testid="videos-upload-dropzone"
          className={cn(
            "flex cursor-pointer flex-col items-center justify-center gap-3 rounded-xl border border-dashed border-border/80 bg-background/40 px-6 py-12 text-center transition-colors hover:border-primary/60",
            isDragActive && "border-primary bg-primary/5",
          )}
        >
          <input {...getInputProps()} />
          <UploadCloud className="size-10 text-muted-foreground" />
          {file ? (
            <div className="flex flex-wrap items-center justify-center gap-2 font-medium">
              <FileVideo className="size-4" />
              <span data-testid="videos-upload-file">{file.name}</span>
              <span className="text-sm font-normal text-muted-foreground">
                ({(file.size / 1024 / 1024).toFixed(1)} MB)
              </span>
            </div>
          ) : (
            <>
              <p className="font-medium">Drag &amp; drop a clip here, or click to browse</p>
              <p className="text-sm text-muted-foreground">mp4, mkv or mov · max 500 MB</p>
            </>
          )}
        </div>

        {rejection && (
          <p role="alert" className="text-sm text-destructive">
            {rejection}
          </p>
        )}

        <div className="space-y-2">
          <label htmlFor="model" className="text-sm font-medium">
            Model
          </label>
          <select
            id="model"
            data-testid="videos-upload-model"
            className="h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
            value={model}
            onChange={(event) => setModel(event.target.value)}
          >
            {MODEL_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </div>

        <Button
          type="submit"
          className="w-full gap-2"
          data-testid="videos-upload-submit"
          disabled={!file || submitting}
        >
          {submitting && <Loader2 className="size-4 animate-spin" />}
          Upload &amp; enqueue
        </Button>
      </form>
    </div>
  );
}
