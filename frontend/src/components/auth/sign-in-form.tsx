"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { REGEXP_ONLY_DIGITS } from "input-otp";
import { ArrowLeftIcon } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Controller, useForm } from "react-hook-form";

import { requestCodeAction, verifyCodeAction } from "@/app/(auth)/actions";
import { AuthCard } from "@/components/auth/auth-card";
import { FormAlert, inputClassName, SubmitButton } from "@/components/auth/form-parts";
import { Button } from "@/components/ui/button";
import { Field, FieldError, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { InputOTP, InputOTPGroup, InputOTPSlot } from "@/components/ui/input-otp";
import type { Portal } from "@/lib/auth/config";
import {
  adminCredentialsSchema,
  type CodeStepValues,
  codeStepSchema,
  type CredentialsValues,
  credentialsSchema,
} from "@/lib/validations/auth";

function useSecondsUntil(target: number): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (target <= Date.now()) return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [target]);
  return Math.max(0, Math.ceil((target - now) / 1000));
}

export function resendDeadline(resendAfter: number): number {
  return Date.now() + resendAfter * 1000;
}

export function SignInForm({ portal }: { portal: Portal }) {
  const [credentials, setCredentials] = useState<CredentialsValues>({ email: "", password: "" });
  const [showCode, setShowCode] = useState(false);
  const [resendAt, setResendAt] = useState(0);

  return (
    <AuthCard
      back={{ href: "/sign-in", label: "Back" }}
      title={portal === "admin" ? "Admin sign in" : "Student sign in"}
      footer={
        portal === "student" ? (
          <span>
            New here?{" "}
            <Link
              href="/sign-up"
              className="font-semibold text-brand-blue underline-offset-4 transition-colors hover:text-navy hover:underline"
            >
              Create an account
            </Link>
          </span>
        ) : undefined
      }
    >
      {!showCode ? (
        <EmailStep
          key="email"
          portal={portal}
          defaultEmail={credentials.email}
          onSent={(values, resendAfter) => {
            setCredentials(values);
            setResendAt(resendDeadline(resendAfter));
            setShowCode(true);
          }}
        />
      ) : (
        <CodeStep
          key="code"
          {...credentials}
          portal={portal}
          resendAt={resendAt}
          onResent={(resendAfter) => setResendAt(resendDeadline(resendAfter))}
          onBack={() => {
            setCredentials({ email: credentials.email, password: "" });
            setShowCode(false);
          }}
        />
      )}
    </AuthCard>
  );
}

function EmailStep({
  portal,
  defaultEmail,
  onSent,
}: {
  portal: Portal;
  defaultEmail: string;
  onSent: (values: CredentialsValues, resendAfter: number) => void;
}) {
  const [serverError, setServerError] = useState<string | null>(null);
  const credentials = portal === "admin" ? adminCredentialsSchema : credentialsSchema;
  const form = useForm<CredentialsValues>({
    resolver: zodResolver(credentials),
    defaultValues: { email: defaultEmail, password: "" },
  });

  async function onSubmit(values: CredentialsValues) {
    setServerError(null);
    const parsed = credentials.parse(values);
    const result = await requestCodeAction(parsed);
    if (result.ok) onSent(parsed, result.resendAfter);
    else setServerError(result.error);
  }

  const { email: emailError, password: passwordError } = form.formState.errors;

  return (
    <form
      noValidate
      onSubmit={form.handleSubmit(onSubmit)}
      className="animate-in fade-in-0 slide-in-from-left-3 duration-300"
    >
      <FieldGroup>
        <Field data-invalid={Boolean(emailError)}>
          <FieldLabel htmlFor="email">Email</FieldLabel>
          <Input
            id="email"
            type="email"
            autoComplete="email"
            autoFocus
            placeholder="you@example.com"
            aria-invalid={Boolean(emailError)}
            className={inputClassName}
            {...form.register("email")}
          />
          <FieldError errors={[emailError]} />
        </Field>
        <Field data-invalid={Boolean(passwordError)}>
          <FieldLabel htmlFor="password">Password</FieldLabel>
          <Input
            id="password"
            type="password"
            autoComplete="current-password"
            aria-invalid={Boolean(passwordError)}
            aria-describedby={passwordError ? "password-error" : undefined}
            className={inputClassName}
            {...form.register("password")}
          />
          <FieldError id="password-error" errors={[passwordError]} />
        </Field>
        <FormAlert message={serverError} />
        <SubmitButton pending={form.formState.isSubmitting}>Continue</SubmitButton>
      </FieldGroup>
    </form>
  );
}

export function CodeStep({
  email,
  password,
  portal,
  resendAt,
  onResent,
  onBack,
}: {
  email: string;
  password: string;
  portal: Portal;
  resendAt: number;
  onResent: (resendAfter: number) => void;
  onBack: () => void;
}) {
  const [serverError, setServerError] = useState<string | null>(null);
  const [resending, setResending] = useState(false);
  const secondsLeft = useSecondsUntil(resendAt);
  const form = useForm<CodeStepValues>({
    resolver: zodResolver(codeStepSchema),
    defaultValues: { code: "" },
  });

  async function onSubmit(values: CodeStepValues) {
    setServerError(null);
    // Redirects on success; only failures come back.
    const result = await verifyCodeAction({ email, password, code: values.code, portal });
    if (result && !result.ok) {
      setServerError(result.error);
      form.reset({ code: "" });
    }
  }

  async function resend() {
    setServerError(null);
    setResending(true);
    const result = await requestCodeAction({ email });
    setResending(false);
    if (result.ok) {
      form.reset({ code: "" });
      onResent(result.resendAfter);
    } else {
      setServerError(result.error);
    }
  }

  const codeError = form.formState.errors.code;
  const submitting = form.formState.isSubmitting;

  return (
    <form
      noValidate
      onSubmit={form.handleSubmit(onSubmit)}
      className="animate-in fade-in-0 slide-in-from-right-3 duration-300"
    >
      <FieldGroup>
        <Field data-invalid={Boolean(codeError)} className="items-center">
          <FieldLabel htmlFor="code" className="sr-only">
            Verification code
          </FieldLabel>
          <p className="text-center text-sm text-muted-foreground">
            Code sent to <span className="font-semibold break-all text-foreground">{email}</span>
          </p>
          <Controller
            control={form.control}
            name="code"
            render={({ field }) => (
              <InputOTP
                id="code"
                maxLength={6}
                pattern={REGEXP_ONLY_DIGITS}
                inputMode="numeric"
                autoComplete="one-time-code"
                autoFocus
                disabled={submitting}
                value={field.value}
                onChange={field.onChange}
                onBlur={field.onBlur}
                onComplete={() => form.handleSubmit(onSubmit)()}
                containerClassName="justify-center"
                aria-invalid={Boolean(codeError)}
              >
                <InputOTPGroup className="gap-1.5 sm:gap-2">
                  {Array.from({ length: 6 }, (_, index) => (
                    <InputOTPSlot
                      key={index}
                      index={index}
                      aria-invalid={Boolean(codeError)}
                      className="size-11 rounded-lg border sm:size-12 bg-white font-heading text-lg font-bold text-foreground first:rounded-lg last:rounded-lg data-[active=true]:border-brand-blue data-[active=true]:ring-brand-blue/20"
                    />
                  ))}
                </InputOTPGroup>
              </InputOTP>
            )}
          />
          <FieldError errors={[codeError]} className="text-center" />
        </Field>

        <FormAlert message={serverError} />
        <SubmitButton pending={submitting}>Verify</SubmitButton>

        <div className="flex items-center justify-between text-sm">
          <Button
            type="button"
            variant="ghost"
            onClick={onBack}
            className="h-9 px-2 text-muted-foreground hover:text-navy"
          >
            <ArrowLeftIcon />
            Edit details
          </Button>
          <Button
            type="button"
            variant="ghost"
            onClick={resend}
            disabled={secondsLeft > 0 || resending}
            className="h-9 px-2 font-semibold text-brand-blue hover:text-navy disabled:text-muted-foreground"
          >
            {secondsLeft > 0 ? `Resend in ${secondsLeft}s` : "Resend code"}
          </Button>
        </div>
      </FieldGroup>
    </form>
  );
}
