"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";

import { registerAction } from "@/app/(auth)/actions";
import { AuthCard } from "@/components/auth/auth-card";
import { FormAlert, inputClassName, SubmitButton } from "@/components/auth/form-parts";
import { resendDeadline, savePendingSignIn } from "@/components/auth/pending-sign-in";
import { Field, FieldError, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { type SignUpValues, signUpSchema } from "@/lib/validations/auth";

export function SignUpForm() {
  const router = useRouter();
  const [serverError, setServerError] = useState<string | null>(null);
  const form = useForm<SignUpValues>({
    resolver: zodResolver(signUpSchema),
    defaultValues: { fullName: "", email: "" },
  });

  async function onSubmit(values: SignUpValues) {
    setServerError(null);
    const parsed = signUpSchema.parse(values);
    const result = await registerAction(parsed);
    if (!result.ok) {
      setServerError(result.error);
      return;
    }
    // New and existing accounts both continue to the code step on sign in.
    savePendingSignIn({ email: parsed.email, resendAt: resendDeadline(result.resendAfter) });
    router.push("/sign-in/student");
  }

  const { errors, isSubmitting } = form.formState;

  return (
    <AuthCard
      title="Create account"
      footer={
        <span>
          Already have an account?{" "}
          <Link
            href="/sign-in/student"
            className="font-semibold text-brand-blue underline-offset-4 transition-colors hover:text-navy hover:underline"
          >
            Sign in
          </Link>
        </span>
      }
    >
      <form noValidate onSubmit={form.handleSubmit(onSubmit)}>
        <FieldGroup>
          <Field data-invalid={Boolean(errors.fullName)}>
            <FieldLabel htmlFor="fullName">Full name</FieldLabel>
            <Input
              id="fullName"
              autoComplete="name"
              autoFocus
              placeholder="Ayesha Khan"
              aria-invalid={Boolean(errors.fullName)}
              className={inputClassName}
              {...form.register("fullName")}
            />
            <FieldError errors={[errors.fullName]} />
          </Field>
          <Field data-invalid={Boolean(errors.email)}>
            <FieldLabel htmlFor="email">Email</FieldLabel>
            <Input
              id="email"
              type="email"
              autoComplete="email"
              placeholder="you@example.com"
              aria-invalid={Boolean(errors.email)}
              className={inputClassName}
              {...form.register("email")}
            />
            <FieldError errors={[errors.email]} />
          </Field>
          <FormAlert message={serverError} />
          <SubmitButton pending={isSubmitting}>Create account</SubmitButton>
        </FieldGroup>
      </form>
    </AuthCard>
  );
}
