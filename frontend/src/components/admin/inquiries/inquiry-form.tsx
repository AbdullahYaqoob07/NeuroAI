"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm } from "react-hook-form";

import { FormAlert, SubmitButton } from "@/components/auth/form-parts";
import { SelectField, TextAreaField } from "@/components/admin/common/form-controls";
import { FieldGroup } from "@/components/ui/field";
import { updateInquiryAction } from "@/lib/admin/actions/inquiries";
import type { Inquiry } from "@/lib/admin/types";
import { inquiryUpdateSchema, type InquiryUpdateValues } from "@/lib/validations/admin";

const STATUS_OPTIONS = [
  { value: "new", label: "New" },
  { value: "in_progress", label: "In progress" },
  { value: "closed", label: "Closed" },
  { value: "spam", label: "Spam" },
];

export function InquiryForm({ inquiry, onDone }: { inquiry: Inquiry; onDone: () => void }) {
  const [serverError, setServerError] = useState<string | null>(null);
  const form = useForm<InquiryUpdateValues>({
    resolver: zodResolver(inquiryUpdateSchema),
    defaultValues: { status: inquiry.status, staffNotes: inquiry.staffNotes ?? "" },
  });
  const { errors, isSubmitting } = form.formState;

  async function onSubmit(values: InquiryUpdateValues) {
    setServerError(null);
    const result = await updateInquiryAction(inquiry.id, values);
    if (!result.ok) return setServerError(result.message);
    onDone();
  }

  return (
    <form noValidate onSubmit={form.handleSubmit(onSubmit)}>
      <FieldGroup className="gap-4">
        <SelectField
          id="inquiry-status"
          label="Status"
          options={STATUS_OPTIONS}
          error={errors.status}
          {...form.register("status")}
        />
        <TextAreaField
          id="inquiry-notes"
          label="Staff notes"
          rows={4}
          error={errors.staffNotes}
          {...form.register("staffNotes")}
        />
        <FormAlert message={serverError} />
        <SubmitButton pending={isSubmitting}>Save</SubmitButton>
      </FieldGroup>
    </form>
  );
}
