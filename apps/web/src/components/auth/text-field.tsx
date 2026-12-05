"use client";

import {
  Controller,
  type Control,
  type FieldValues,
  type Path,
} from "react-hook-form";
import {
  Field,
  FieldDescription,
  FieldError,
  FieldLabel,
} from "@/components/ui/field";
import { Input } from "@/components/ui/input";

// One labelled input of a react-hook-form form, in the shadcn Field layout: the label, the input,
// and the error from zod or from the API (setError) underneath. Values stay after an error (E29).
export function TextField<
  TValues extends FieldValues,
  TParsed extends FieldValues,
>({
  control,
  name,
  label,
  type = "text",
  autoComplete,
  description,
}: {
  control: Control<TValues, unknown, TParsed>;
  name: Path<TValues>;
  label: string;
  type?: "text" | "email" | "password";
  autoComplete?: string;
  description?: string;
}) {
  return (
    <Controller
      control={control}
      name={name}
      render={({ field, fieldState }) => (
        <Field data-invalid={fieldState.invalid}>
          <FieldLabel htmlFor={field.name}>{label}</FieldLabel>
          <Input
            {...field}
            id={field.name}
            type={type}
            autoComplete={autoComplete}
            spellCheck={type === "email" ? false : undefined}
            aria-invalid={fieldState.invalid}
          />
          {description && <FieldDescription>{description}</FieldDescription>}
          {fieldState.invalid && <FieldError errors={[fieldState.error]} />}
        </Field>
      )}
    />
  );
}
