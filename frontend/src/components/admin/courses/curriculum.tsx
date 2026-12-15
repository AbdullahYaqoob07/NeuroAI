"use client";

import {
  ArrowDownIcon,
  ArrowUpIcon,
  FileTextIcon,
  FolderPlusIcon,
  PencilIcon,
  PlayCircleIcon,
  PlusIcon,
  Trash2Icon,
} from "lucide-react";
import { useOptimistic, useState, useTransition } from "react";
import { toast } from "sonner";

import { ConfirmAction } from "@/components/admin/common/confirm-action";
import { StatusBadge } from "@/components/admin/common/status-badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Sheet, SheetContent, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Switch } from "@/components/ui/switch";
import {
  deleteLessonAction,
  deleteModuleAction,
  reorderLessonsAction,
  setLessonPublishedAction,
} from "@/lib/admin/actions/curriculum";
import { minutes } from "@/lib/admin/format";
import type { CourseModule, Lesson } from "@/lib/admin/types";

import { primaryButton } from "./course-dialogs";
import { LessonForm } from "./lesson-form";
import { ModuleForm } from "./module-form";

type LessonEditor = { lesson?: Lesson; moduleId?: string } | null;
type ModuleEditor = { module?: CourseModule } | null;

const iconButton =
  "grid size-8 place-items-center rounded-lg text-muted-foreground transition-all duration-200 hover:bg-white hover:text-brand-blue hover:shadow-sm disabled:pointer-events-none disabled:opacity-30";

export function Curriculum({
  courseId,
  modules,
  lessons,
}: {
  courseId: string;
  modules: CourseModule[];
  lessons: Lesson[];
}) {
  const [ordered, setOptimisticOrder] = useOptimistic(
    [...lessons].sort((a, b) => a.position - b.position),
  );
  const [, startTransition] = useTransition();
  // Editor data outlives the open flag so sheets and dialogs can animate out with content.
  const [lessonEditor, setLessonEditorState] = useState<LessonEditor>(null);
  const [lessonOpen, setLessonOpen] = useState(false);
  const [moduleEditor, setModuleEditorState] = useState<ModuleEditor>(null);
  const [moduleOpen, setModuleOpen] = useState(false);
  const setLessonEditor = (editor: LessonEditor) => {
    if (editor) setLessonEditorState(editor);
    setLessonOpen(editor !== null);
  };
  const setModuleEditor = (editor: ModuleEditor) => {
    if (editor) setModuleEditorState(editor);
    setModuleOpen(editor !== null);
  };

  const sortedModules = [...modules].sort((a, b) => a.position - b.position);
  const groups: { module: CourseModule | null; lessons: Lesson[] }[] = [
    ...sortedModules.map((module) => ({
      module,
      lessons: ordered.filter((l) => l.moduleId === module.id),
    })),
  ];
  const loose = ordered.filter((l) => !l.moduleId || !modules.some((m) => m.id === l.moduleId));
  if (loose.length) groups.push({ module: null, lessons: loose });

  function move(lesson: Lesson, siblings: Lesson[], direction: -1 | 1) {
    const index = siblings.findIndex((l) => l.id === lesson.id);
    const neighbour = siblings[index + direction];
    if (!neighbour) return;
    const next = [...ordered];
    const a = next.findIndex((l) => l.id === lesson.id);
    const b = next.findIndex((l) => l.id === neighbour.id);
    [next[a], next[b]] = [next[b], next[a]];
    startTransition(async () => {
      setOptimisticOrder(next);
      const result = await reorderLessonsAction(courseId, next.map((l) => l.id));
      if (!result.ok) toast.error(result.message);
    });
  }

  function togglePublished(lesson: Lesson, isPublished: boolean) {
    startTransition(async () => {
      setOptimisticOrder(ordered.map((l) => (l.id === lesson.id ? { ...l, isPublished } : l)));
      const result = await setLessonPublishedAction(courseId, lesson.id, isPublished);
      if (!result.ok) toast.error(result.message);
    });
  }

  return (
    <section className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="font-heading text-lg font-bold tracking-wide text-navy uppercase">
          Curriculum
        </h2>
        <div className="flex gap-2">
          <Button
            variant="outline"
            onClick={() => setModuleEditor({})}
            className="h-10 rounded-full bg-white px-4 font-semibold transition-all duration-300 hover:-translate-y-0.5 hover:border-brand-blue hover:text-brand-blue hover:shadow-md"
          >
            <FolderPlusIcon />
            Add module
          </Button>
          <Button onClick={() => setLessonEditor({})} className={primaryButton}>
            <PlusIcon />
            Add lesson
          </Button>
        </div>
      </div>

      {groups.length === 0 ? (
        <div className="surface px-6 py-12 text-center text-muted-foreground">
          No modules or lessons yet.
        </div>
      ) : null}

      {groups.map(({ module, lessons: items }, groupIndex) => (
        <div
          key={module?.id ?? "loose"}
          className="surface rise-in overflow-hidden"
          style={{ "--stagger": groupIndex } as React.CSSProperties}
        >
          <div className="flex flex-wrap items-center gap-3 border-b border-border/70 bg-secondary/40 px-5 py-3">
            <span className="grid size-8 place-items-center rounded-lg bg-navy font-heading text-sm font-bold text-white">
              {module ? groupIndex + 1 : "–"}
            </span>
            <h3 className="flex-1 font-heading font-bold text-navy">
              {module?.title ?? "Lessons without a module"}
            </h3>
            {module ? (
              <>
                <StatusBadge status={module.isPublished ? "published" : "draft"} />
                <button
                  type="button"
                  aria-label="Edit module"
                  className={iconButton}
                  onClick={() => setModuleEditor({ module })}
                >
                  <PencilIcon className="size-4" />
                </button>
                <ConfirmAction
                  title="Delete this module?"
                  description="Its lessons stay in the course without a module."
                  confirmLabel="Delete"
                  success="Module deleted"
                  destructive
                  run={() => deleteModuleAction(courseId, module.id)}
                  trigger={(open) => (
                    <button type="button" aria-label="Delete module" className={iconButton} onClick={open}>
                      <Trash2Icon className="size-4" />
                    </button>
                  )}
                />
                <button
                  type="button"
                  aria-label="Add lesson to module"
                  className={iconButton}
                  onClick={() => setLessonEditor({ moduleId: module.id })}
                >
                  <PlusIcon className="size-4" />
                </button>
              </>
            ) : null}
          </div>

          {items.length === 0 ? (
            <p className="px-5 py-6 text-sm text-muted-foreground">No lessons in this module.</p>
          ) : (
            <ul className="divide-y divide-border/60">
              {items.map((lesson, index) => {
                const Icon = lesson.lessonType === "video" ? PlayCircleIcon : FileTextIcon;
                return (
                  <li
                    key={lesson.id}
                    className="group flex items-center gap-3 px-5 py-3 transition-colors duration-300 hover:bg-secondary/40"
                  >
                    <div className="flex flex-col">
                      <button
                        type="button"
                        aria-label="Move up"
                        disabled={index === 0}
                        className={iconButton + " size-6"}
                        onClick={() => move(lesson, items, -1)}
                      >
                        <ArrowUpIcon className="size-3.5" />
                      </button>
                      <button
                        type="button"
                        aria-label="Move down"
                        disabled={index === items.length - 1}
                        className={iconButton + " size-6"}
                        onClick={() => move(lesson, items, 1)}
                      >
                        <ArrowDownIcon className="size-3.5" />
                      </button>
                    </div>
                    <span className="grid size-9 shrink-0 place-items-center rounded-xl bg-brand-blue/10 text-brand-blue transition-all duration-300 group-hover:scale-110 group-hover:bg-brand-blue group-hover:text-white">
                      <Icon className="size-4.5" />
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="truncate font-medium text-navy">{lesson.title}</p>
                      <p className="flex items-center gap-2 text-xs text-muted-foreground">
                        {lesson.lessonType === "video" ? (
                          <>
                            {minutes(lesson.durationSeconds)}
                            <StatusBadge status={lesson.videoStatus} className="py-0 text-[0.7rem]" />
                          </>
                        ) : (
                          "Text lesson"
                        )}
                      </p>
                    </div>
                    <label className="hidden items-center gap-2 text-xs text-muted-foreground sm:flex">
                      {lesson.isPublished ? "Published" : "Hidden"}
                      <Switch
                        checked={lesson.isPublished}
                        onCheckedChange={(value) => togglePublished(lesson, Boolean(value))}
                        className="data-checked:bg-brand-blue"
                      />
                    </label>
                    <button
                      type="button"
                      aria-label="Edit lesson"
                      className={iconButton}
                      onClick={() => setLessonEditor({ lesson })}
                    >
                      <PencilIcon className="size-4" />
                    </button>
                    <ConfirmAction
                      title="Delete this lesson?"
                      description="Students lose access to it. Their past progress is kept."
                      confirmLabel="Delete"
                      success="Lesson deleted"
                      destructive
                      run={() => deleteLessonAction(courseId, lesson.id)}
                      trigger={(open) => (
                        <button type="button" aria-label="Delete lesson" className={iconButton} onClick={open}>
                          <Trash2Icon className="size-4" />
                        </button>
                      )}
                    />
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      ))}

      <Sheet open={lessonOpen} onOpenChange={(open) => !open && setLessonEditor(null)}>
        <SheetContent className="w-full overflow-y-auto sm:max-w-lg">
          <SheetHeader>
            <SheetTitle className="font-heading text-xl text-navy">
              {lessonEditor?.lesson ? "Edit lesson" : "New lesson"}
            </SheetTitle>
          </SheetHeader>
          {lessonEditor ? (
            <div className="px-4 pb-6">
              <LessonForm
                key={lessonEditor.lesson?.id ?? "new"}
                courseId={courseId}
                modules={sortedModules}
                lesson={lessonEditor.lesson}
                defaultModuleId={lessonEditor.moduleId}
                onDone={() => {
                  toast.success(lessonEditor.lesson ? "Lesson saved" : "Lesson added");
                  setLessonEditor(null);
                }}
              />
            </div>
          ) : null}
        </SheetContent>
      </Sheet>

      <Dialog open={moduleOpen} onOpenChange={(open) => !open && setModuleEditor(null)}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle className="font-heading text-xl text-navy">
              {moduleEditor?.module ? "Edit module" : "New module"}
            </DialogTitle>
          </DialogHeader>
          {moduleEditor ? (
            <ModuleForm
              key={moduleEditor.module?.id ?? "new"}
              courseId={courseId}
              module={moduleEditor.module}
              onDone={() => {
                toast.success(moduleEditor.module ? "Module saved" : "Module added");
                setModuleEditor(null);
              }}
            />
          ) : null}
        </DialogContent>
      </Dialog>
    </section>
  );
}
