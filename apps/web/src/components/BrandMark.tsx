"use client";

export function BrandMark({ size = 26 }: { size?: number }) {
  return (
    <span
      className="inline-flex shrink-0 items-center justify-center overflow-hidden rounded-[23%] bg-zinc-950 text-white shadow-2xs dark:bg-white dark:text-zinc-950"
      style={{ width: size, height: size }}
      aria-hidden="true"
    >
      <svg
        width={size}
        height={size}
        viewBox="0 0 32 32"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
      >
        <path
          d="M10 6.5H20V10.5H11.6L10.5 11.6V12.6L17.9 20H12.3L6.5 14.2V10L10 6.5Z"
          fill="currentColor"
        />
        <path
          d="M14.1 12H19.7L25.5 17.8V22L22 25.5H6.5V21.5H20.4L21.5 20.4V19.4L14.1 12Z"
          fill="currentColor"
        />
        <rect x="21.5" y="6.5" width="4" height="4" rx="0.5" fill="#10B981" />
      </svg>
    </span>
  );
}
