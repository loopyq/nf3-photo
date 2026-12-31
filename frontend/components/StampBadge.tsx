import type { CSSProperties } from "react";
import { cn } from "@/lib/utils";

/**
 * Оттиск-печать — единственный по-настоящему смелый акцентный элемент бренда,
 * второй цвет помимо латуни (--stamp). Настоящие пропуска/билеты заверяют
 * штампом — этот же приём, не декоративная плашка ради красоты. Рисуется SVG
 * (не картинка), mix-blend-mode делает его похожим на реальный оттиск на бумаге.
 */
export function StampBadge({
  label = "ГОСТЬ",
  rotate = -9,
  className,
}: {
  label?: string;
  rotate?: number;
  className?: string;
}) {
  const style = { "--stamp-rotate": `${rotate}deg` } as CSSProperties;

  return (
    <svg
      viewBox="0 0 120 120"
      className={cn("stamp-mark animate-stamp-in", className)}
      style={style}
      aria-hidden
    >
      <defs>
        <path id="stamp-ring" d="M 60,11 A 49,49 0 1,1 59.9,11" fill="none" />
      </defs>
      <circle
        cx="60"
        cy="60"
        r="53"
        fill="none"
        stroke="var(--stamp)"
        strokeWidth="2"
        strokeDasharray="1.2 3.2"
        strokeLinecap="round"
      />
      <circle cx="60" cy="60" r="43" fill="none" stroke="var(--stamp)" strokeWidth="1" />
      <text
        fontSize="8.5"
        fill="var(--stamp)"
        style={{ fontFamily: "var(--font-mono)", letterSpacing: "2.5px" }}
      >
        <textPath href="#stamp-ring" startOffset="1">
          NF3 ЛЕНТА &#8226; NF3 ЛЕНТА &#8226;
        </textPath>
      </text>
      <text
        x="60"
        y="67"
        textAnchor="middle"
        fontSize="18"
        fontWeight={700}
        fill="var(--stamp)"
        style={{ fontFamily: "var(--font-display)" }}
      >
        {label}
      </text>
    </svg>
  );
}
