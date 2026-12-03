import { ImageResponse } from "next/og";

export const alt = "SmartResume - Fact-Grounded 1-Page Resume & Career Platform";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default function OpenGraphImage() {
  return new ImageResponse(
    (
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          backgroundColor: "#09090b",
          color: "#ffffff",
          padding: "56px 64px",
          fontFamily: "sans-serif",
          backgroundImage:
            "radial-gradient(circle at 85% 20%, rgba(16, 185, 129, 0.16), transparent 45%)",
        }}
      >
        {/* Top Brand Bar */}
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "14px" }}>
            <div
              style={{
                width: "44px",
                height: "44px",
                borderRadius: "11px",
                backgroundColor: "#18181b",
                border: "1px solid #27272a",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
              }}
            >
              <svg width="26" height="26" viewBox="0 0 32 32" fill="none">
                <path d="M11 7.5H23.5L20 14H7.5L11 7.5Z" fill="#FAFAFA" />
                <path d="M12 18H24.5L21 24.5H8.5L12 18Z" fill="#FAFAFA" />
                <rect x="21" y="7.5" width="3.5" height="3.5" rx="0.9" fill="#10B981" />
              </svg>
            </div>
            <div style={{ fontSize: "26px", fontWeight: 700, letterSpacing: "-0.02em" }}>
              SmartResume
            </div>
          </div>
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: "8px",
              borderRadius: "8px",
              border: "1px solid rgba(16, 185, 129, 0.35)",
              backgroundColor: "rgba(16, 185, 129, 0.12)",
              padding: "8px 16px",
              fontSize: "16px",
              fontWeight: 600,
              color: "#34d399",
            }}
          >
            0% FABRICATED SKILLS · STRICT 1-PAGE PDF
          </div>
        </div>

        {/* Hero Statement */}
        <div style={{ display: "flex", flexDirection: "column", gap: "18px", maxWidth: "960px" }}>
          <div
            style={{
              fontSize: "58px",
              fontWeight: 700,
              lineHeight: 1.08,
              letterSpacing: "-0.03em",
              color: "#fafafa",
            }}
          >
            Precision-tailored resumes built strictly from verified experience.
          </div>
          <div style={{ fontSize: "24px", lineHeight: 1.4, color: "#a1a1aa" }}>
            Paste any job URL for an ATS-audited 1-page PDF, formal cover letter, hosted recruiter link,
            and STAR mock interview prep.
          </div>
        </div>

        {/* Bottom Proof Strip */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            borderTop: "1px solid #27272a",
            paddingTop: "24px",
          }}
        >
          <div style={{ display: "flex", gap: "36px" }}>
            <div style={{ display: "flex", flexDirection: "column" }}>
              <span style={{ fontSize: "14px", color: "#71717a", textTransform: "uppercase" }}>
                ATS Match Lift
              </span>
              <span style={{ fontSize: "24px", fontWeight: 700, color: "#34d399" }}>
                54 → 91 (+37)
              </span>
            </div>
            <div style={{ display: "flex", flexDirection: "column" }}>
              <span style={{ fontSize: "14px", color: "#71717a", textTransform: "uppercase" }}>
                Exports
              </span>
              <span style={{ fontSize: "24px", fontWeight: 700, color: "#fafafa" }}>
                PDF, DOCX &amp; .zip
              </span>
            </div>
            <div style={{ display: "flex", flexDirection: "column" }}>
              <span style={{ fontSize: "14px", color: "#71717a", textTransform: "uppercase" }}>
                Free Tier
              </span>
              <span style={{ fontSize: "24px", fontWeight: 700, color: "#fafafa" }}>
                10 Resumes / Mo
              </span>
            </div>
          </div>
          <div style={{ fontSize: "20px", fontWeight: 600, color: "#d4d4d8" }}>
            smartresume.dev
          </div>
        </div>
      </div>
    ),
    { ...size }
  );
}
