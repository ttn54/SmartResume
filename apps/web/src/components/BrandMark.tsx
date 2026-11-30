"use client";

export function BrandMark({ size = 26 }: { size?: number }) {
  return (
    <span
      className="inline-flex shrink-0 items-center justify-center rounded-md bg-zinc-950 text-white dark:bg-white dark:text-zinc-950"
      style={{ width: size, height: size }}
      aria-hidden="true"
    >
      <svg
        width={Math.round(size * 0.62)}
        height={Math.round(size * 0.62)}
        viewBox="0 0 16 16"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
      >
        <rect x="2" y="2" width="12" height="12" rx="1.75" stroke="currentColor" strokeWidth="1.5" />
        <path d="M5 5.5H11" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
        <path d="M5 8.25H9.5" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
        <path d="M5 11H7.75" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
      </svg>
    </span>
  );
}
