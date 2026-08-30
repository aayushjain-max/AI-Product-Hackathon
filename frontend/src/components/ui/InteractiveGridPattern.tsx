import React, { useState } from "react";
import { cn } from "@/lib/utils";

export interface InteractiveGridPatternProps extends React.SVGProps<SVGSVGElement> {
  width?: number;
  height?: number;
  squares?: [number, number]; // [horizontal, vertical]
  className?: string;
  squaresClassName?: string;
}

/**
 * InteractiveGridPattern renders an interactive background grid made with SVGs.
 * As per Magic UI: https://magicui.design/docs/components/interactive-grid-pattern
 */
export function InteractiveGridPattern({
  width = 40,
  height = 40,
  squares = [50, 40],
  className,
  squaresClassName,
  ...props
}: InteractiveGridPatternProps) {
  const [horizontal, vertical] = squares;
  const [hoveredSquare, setHoveredSquare] = useState<number | null>(null);

  return (
    <svg
      width={width * horizontal}
      height={height * vertical}
      className={cn(
        "absolute inset-0 h-full w-full pointer-events-auto select-none border border-gray-400/20",
        className
      )}
      {...props}
    >
      {Array.from({ length: horizontal * vertical }).map((_, index) => {
        const x = (index % horizontal) * width;
        const y = Math.floor(index / horizontal) * height;
        const isHovered = hoveredSquare === index;
        return (
          <rect
            key={index}
            x={x}
            y={y}
            width={width}
            height={height}
            className={cn(
              "stroke-gray-400/30 cursor-pointer transition-all duration-75 ease-out not-[&:hover]:duration-700",
              "hover:fill-primary/20 hover:stroke-primary/40 dark:hover:fill-primary/30 dark:hover:stroke-primary/50",
              isHovered ? "fill-primary/20 stroke-primary/40" : "fill-transparent",
              squaresClassName
            )}
            onMouseEnter={() => setHoveredSquare(index)}
            onMouseLeave={() => setHoveredSquare(null)}
          />
        );
      })}
    </svg>
  );
}

export default InteractiveGridPattern;
