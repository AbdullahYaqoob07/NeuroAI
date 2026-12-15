"use client";

import { ChevronDownIcon } from "lucide-react";
import type { ComponentProps, ReactNode } from "react";
import type { FieldError as RhfFieldError } from "react-hook-form";

import { cn } from "cn";

import { Field, FieldDescription, FieldError, FieldLabel } from "@/components/ui/field";
import { Switch } from "@/components/ui/switch";

/** Shared input styling for admin forms: rounded, soft border, brand-blue focus ring. */
export const controlClass =
  "w-full rounded-lg border border-input bg-white px-3 text-sm text-foreground shadow-xs transition-all duration-200 outline-none placeholder:text-muted-foreground/70 focus:border-brand-blue focus:ring-4 focus:ring-brand-blue/15 aria-invalid:border-destructive aria-invalid:ring-destructive/15 disabled:cursor-not-allowed disabled:bg-secondary/60";

type Wrap = {
  id: string;
  label: string;
  error?: RhfFieldError;
  hint?: ReactNode;
  className?: string;
};

function FormField({ id, label, error, hint, className, children }: Wrap & { children: ReactNode }) {
  return (
    <Field data-invalid={Boolean(error)} className={className}>
      <FieldLabel htmlFor={id}>{label}</FieldLabel>
      {children}
      {hint && !error ? <FieldDescription>{hint}</FieldDescription> : null}
      <FieldError errors={[error]} />
    </Field>
  );
}

export function TextField({
  id,
  label,
  error,
  hint,
  className,
  ...input
}: Wrap & ComponentProps<"input">) {
  return (
    <FormField id={id} label={label} error={error} hint={hint} className={className}>
      <input id={id} aria-invalid={Boolean(error)} className={cn(controlClass, "h-10")} {...input} />
    </FormField>
  );
}

export function TextAreaField({
  id,
  label,
  error,
  hint,
  className,
  ...input
}: Wrap & ComponentProps<"textarea">) {
  return (
    <FormField id={id} label={label} error={error} hint={hint} className={className}>
      <textarea
        id={id}
        rows={4}
        aria-invalid={Boolean(error)}
        className={cn(controlClass, "min-h-24 resize-y py-2")}
        {...input}
      />
    </FormField>
  );
}

export function SelectField({
  id,
  label,
  error,
  hint,
  className,
  options,
  ...select
}: Wrap & ComponentProps<"select"> & { options: { value: string; label: string }[] }) {
  return (
    <FormField id={id} label={label} error={error} hint={hint} className={className}>
      <div className="relative">
        <select
          id={id}
          aria-invalid={Boolean(error)}
          className={cn(controlClass, "h-10 appearance-none pr-9")}
          {...select}
        >
          {options.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
        <ChevronDownIcon className="pointer-events-none absolute top-1/2 right-3 size-4 -translate-y-1/2 text-muted-foreground" />
      </div>
    </FormField>
  );
}

export function SwitchField({
  id,
  label,
  description,
  checked,
  onCheckedChange,
  error,
}: {
  id: string;
  label: string;
  description?: string;
  checked: boolean;
  onCheckedChange: (checked: boolean) => void;
  error?: RhfFieldError;
}) {
  return (
    <Field data-invalid={Boolean(error)}>
      <label
        htmlFor={id}
        className="flex cursor-pointer items-center justify-between gap-4 rounded-xl border border-border bg-secondary/40 px-4 py-3 transition-colors hover:bg-secondary"
      >
        <span>
          <span className="block text-sm font-medium text-navy">{label}</span>
          {description ? (
            <span className="block text-xs text-muted-foreground">{description}</span>
          ) : null}
        </span>
        <Switch
          id={id}
          checked={checked}
          onCheckedChange={(value) => onCheckedChange(Boolean(value))}
          className="data-checked:bg-brand-blue"
        />
      </label>
      <FieldError errors={[error]} />
    </Field>
  );
}
