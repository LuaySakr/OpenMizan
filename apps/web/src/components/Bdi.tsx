import type { ReactNode } from "react";

interface BdiProps {
  children: ReactNode;
}

/** Isolates tickers, URLs, accession numbers, and formulas for safe Arabic RTL / English LTR rendering. */
export function Bdi({ children }: BdiProps) {
  return (
    <bdi dir="ltr" className="bidi-ltr">
      {children}
    </bdi>
  );
}
