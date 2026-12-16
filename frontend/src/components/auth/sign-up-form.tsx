"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useState } from "react";
import { useForm } from "react-hook-form";

import { registerAction } from "@/app/(auth)/actions";
import { AuthCard } from "@/components/auth/auth-card";
import { FormAlert, inputClassName, SubmitButton } from "@/components/auth/form-parts";
import { CodeStep, resendDeadline } from "@/components/auth/sign-in-form";
import { Field, FieldError, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { type SignUpValues, signUpSchema } from "@/lib/validations/auth";

export function SignUpForm() {
  const [pending, setPending] = useState<Pick<SignUpValues, "email" | "password"> | null>(null);
  const [resendAt, setResendAt] = useState(0);
  const [serverError, setServerError] = useState<string | null>(null);
  const form = useForm<SignUpValues>({
    resolver: zodResolver(signUpSchema),
    defaultValues: { firstName: "", lastName: "", email: "", password: "", confirmPassword: "" },
  });

  async function onSubmit(values: SignUpValues) {
    setServerError(null);
    const parsed = signUpSchema.parse(values);
    const { email, firstName, lastName, password } = parsed;
    const result = await registerAction({ email, firstName, lastName });
    if (!result.ok) {
      setServerError(result.error);
      return;
    }
    form.resetField("password");
    form.resetField("confirmPassword");
    setPending({ email, password });
    setResendAt(resendDeadline(result.resendAfter));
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
      {pending ? (
        <CodeStep
          {...pending}
          portal="student"
          resendAt={resendAt}
          onResent={(seconds) => setResendAt(resendDeadline(seconds))}
          onBack={() => setPending(null)}
        />
      ) : (
        <form noValidate onSubmit={form.handleSubmit(onSubmit)}>
          <FieldGroup>
            {([
              { name: "firstName", label: "First name", autoComplete: "given-name" },
              { name: "lastName", label: "Last name", autoComplete: "family-name" },
            ] as const).map(({ name, label, autoComplete }) => (
              <Field key={name} data-invalid={Boolean(errors[name])}>
                <FieldLabel htmlFor={name}>{label}</FieldLabel>
                <Input
                  id={name}
                  autoComplete={autoComplete}
                  aria-invalid={Boolean(errors[name])}
                  className={inputClassName}
                  {...form.register(name)}
                />
                <FieldError errors={[errors[name]]} />
              </Field>
            ))}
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
            <Field data-invalid={Boolean(errors.password)}>
              <FieldLabel htmlFor="password">Password</FieldLabel>
              <Input
                id="password"
                type="password"
                autoComplete="new-password"
                aria-invalid={Boolean(errors.password)}
                aria-describedby="password-requirements"
                className={inputClassName}
                {...form.register("password", { deps: "confirmPassword" })}
              />
              <p id="password-requirements" className="text-sm text-muted-foreground">
                Password must contain one uppercase letter and one special character.
              </p>
              <FieldError errors={[errors.password]} />
            </Field>
            <Field data-invalid={Boolean(errors.confirmPassword)}>
              <FieldLabel htmlFor="confirmPassword">Confirm password</FieldLabel>
              <Input
                id="confirmPassword"
                type="password"
                autoComplete="new-password"
                aria-invalid={Boolean(errors.confirmPassword)}
                aria-describedby={errors.confirmPassword ? "confirm-password-error" : undefined}
                className={inputClassName}
                {...form.register("confirmPassword")}
              />
              <FieldError id="confirm-password-error" errors={[errors.confirmPassword]} />
            </Field>
            <FormAlert message={serverError} />
            <SubmitButton pending={isSubmitting}>Create account</SubmitButton>
          </FieldGroup>
        </form>
      )}
    </AuthCard>
  );
}
