"use client";

/** Form inputs in the shared design: pill inputs, grey hairline borders. */

import {
  useId,
  useRef,
  useState,
  type ChangeEvent,
  type InputHTMLAttributes,
  type SelectHTMLAttributes,
  type TextareaHTMLAttributes,
} from "react";
import styles from "./fields.module.css";

interface LabelledProps {
  label: string;
  narrow?: boolean;
}

export function TextField({
  label,
  narrow,
  className,
  ...rest
}: LabelledProps & InputHTMLAttributes<HTMLInputElement>) {
  const id = useId();
  return (
    <div className={[styles.field, className].filter(Boolean).join(" ")}>
      <label className={styles.label} htmlFor={id}>
        {label}
      </label>
      <input
        id={id}
        className={narrow ? `${styles.input} ${styles.inputNarrow}` : styles.input}
        {...rest}
      />
    </div>
  );
}

export function SelectField({
  label,
  className,
  children,
  ...rest
}: LabelledProps & SelectHTMLAttributes<HTMLSelectElement>) {
  const id = useId();
  return (
    <div className={[styles.field, className].filter(Boolean).join(" ")}>
      <label className={styles.label} htmlFor={id}>
        {label}
      </label>
      <select id={id} className={styles.select} {...rest}>
        {children}
      </select>
    </div>
  );
}

export function TextAreaField({
  label,
  className,
  ...rest
}: LabelledProps & TextareaHTMLAttributes<HTMLTextAreaElement>) {
  const id = useId();
  return (
    <div className={[styles.field, className].filter(Boolean).join(" ")}>
      <label className={styles.label} htmlFor={id}>
        {label}
      </label>
      <textarea id={id} className={styles.textarea} {...rest} />
    </div>
  );
}

export function CheckField({
  label,
  className,
  ...rest
}: { label: string; className?: string } & InputHTMLAttributes<HTMLInputElement>) {
  return (
    <label className={[styles.check, className].filter(Boolean).join(" ")}>
      <input type="checkbox" className={styles.checkbox} {...rest} />
      <span className={styles.checkText}>{label}</span>
    </label>
  );
}

export function FileField({
  label,
  accept,
  onFile,
}: {
  label: string;
  accept: string;
  onFile: (file: File | null) => void;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [name, setName] = useState<string | null>(null);
  const handleChange = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0] ?? null;
    setName(file ? file.name : null);
    onFile(file);
  };
  return (
    <div className={styles.file}>
      <input
        ref={inputRef}
        type="file"
        accept={accept}
        className={styles.fileInput}
        onChange={handleChange}
        aria-label={label}
      />
      <button
        type="button"
        className={styles.fileButton}
        onClick={() => inputRef.current?.click()}
      >
        {label}
      </button>
      {name && <span className={styles.fileName}>{name}</span>}
    </div>
  );
}

export function ErrorNote({ message, className }: { message: string; className?: string }) {
  return (
    <p role="alert" className={[styles.error, className].filter(Boolean).join(" ")}>
      {message}
    </p>
  );
}
