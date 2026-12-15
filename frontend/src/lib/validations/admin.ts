import { z } from "zod";

/** Form schemas shared by admin client forms and the server actions that re-validate them. */

const optionalText = (max: number) => z.string().trim().max(max);

export const slugify = (value: string) =>
  value
    .toLowerCase()
    .normalize("NFKD")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 120);

export const courseSchema = z
  .object({
    title: z.string().trim().min(1, "Enter a title.").max(160),
    slug: z
      .string()
      .trim()
      .min(1, "Enter a URL slug.")
      .max(120)
      .regex(/^[a-z0-9]+(?:-[a-z0-9]+)*$/, "Use lowercase letters, numbers and dashes."),
    categoryId: z.string(),
    format: z.enum(["recorded", "live", "hybrid"]),
    price: z
      .string()
      .trim()
      .refine((v) => v === "" || (/^\d+(\.\d{1,2})?$/.test(v) && Number(v) >= 0.5), {
        message: "Enter a price of at least $0.50.",
      }),
    durationText: optionalText(80),
    summary: optionalText(300),
    description: optionalText(30_000),
    liveSchedule: optionalText(500),
    liveJoinUrl: z
      .string()
      .trim()
      .max(500)
      .refine((v) => v === "" || /^https:\/\/\S+$/.test(v), "Use an https:// link."),
  })
  .refine((v) => v.format === "recorded" || v.liveSchedule !== "", {
    path: ["liveSchedule"],
    message: "Live courses need a schedule.",
  })
  .refine((v) => v.format === "recorded" || v.liveJoinUrl !== "", {
    path: ["liveJoinUrl"],
    message: "Live courses need a join link.",
  });
export type CourseValues = z.infer<typeof courseSchema>;

export const moduleSchema = z.object({
  title: z.string().trim().min(1, "Enter a title.").max(160),
  isPublished: z.boolean(),
});
export type ModuleValues = z.infer<typeof moduleSchema>;

export const lessonSchema = z
  .object({
    title: z.string().trim().min(1, "Enter a title.").max(160),
    lessonType: z.enum(["video", "text"]),
    moduleId: z.string(),
    description: optionalText(2000),
    body: optionalText(50_000),
    videoProviderId: optionalText(255),
    videoStatus: z.enum(["none", "uploading", "processing", "ready", "failed"]),
    durationMinutes: z
      .string()
      .trim()
      .refine((v) => v === "" || (/^\d+$/.test(v) && Number(v) > 0 && Number(v) <= 1440), {
        message: "Enter whole minutes.",
      }),
    isPublished: z.boolean(),
  })
  .refine((v) => !(v.isPublished && v.lessonType === "video" && v.videoStatus !== "ready"), {
    path: ["isPublished"],
    message: "A video lesson can be published once its video is ready.",
  });
export type LessonValues = z.infer<typeof lessonSchema>;

export const manualEnrollmentSchema = z.object({
  userId: z.string().min(1, "Choose a student."),
  courseId: z.string().min(1, "Choose a course."),
  grantNote: optionalText(500),
});
export type ManualEnrollmentValues = z.infer<typeof manualEnrollmentSchema>;

export const inquiryUpdateSchema = z.object({
  status: z.enum(["new", "in_progress", "closed", "spam"]),
  staffNotes: optionalText(5000),
});
export type InquiryUpdateValues = z.infer<typeof inquiryUpdateSchema>;

export const uuidSchema = z.uuid();
