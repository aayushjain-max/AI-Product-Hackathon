'use client';

import { motion, useMotionValue, useSpring, useTransform, AnimatePresence, type SpringOptions } from 'motion/react';
import React, { Children, cloneElement, useEffect, useMemo, useRef, useState } from 'react';

import './Dock.css';

export interface DockItemData {
  icon: React.ReactNode;
  label: string;
  onClick?: () => void;
  className?: string;
}

export interface DockItemProps {
  children: React.ReactNode;
  className?: string;
  onClick?: () => void;
  mousePos: ReturnType<typeof useMotionValue<number>>;
  spring: SpringOptions;
  distance: number;
  magnification: number;
  baseItemSize: number;
  label: string;
  direction?: 'horizontal' | 'vertical';
}

function DockItem({
  children,
  className = '',
  onClick,
  mousePos,
  spring,
  distance,
  magnification,
  baseItemSize,
  label,
  direction = 'horizontal'
}: DockItemProps) {
  const ref = useRef<HTMLDivElement>(null);
  const isHovered = useMotionValue(0);
  const cachedPos = useRef<number | null>(null);

  const mouseDistance = useTransform(mousePos, val => {
    if (val === Infinity) {
      cachedPos.current = null;
      return Infinity;
    }
    if (cachedPos.current === null && ref.current) {
      const rect = ref.current.getBoundingClientRect();
      cachedPos.current = direction === 'vertical' ? rect.y : rect.x;
    }
    const pos = cachedPos.current ?? 0;
    return val - pos - baseItemSize / 2;
  });

  const targetSize = useTransform(mouseDistance, [-distance, 0, distance], [baseItemSize, magnification, baseItemSize]);
  const size = useSpring(targetSize, spring);

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      onClick?.();
    }
  };

  return (
    <motion.div
      ref={ref}
      style={{
        width: size,
        height: size
      }}
      onHoverStart={() => isHovered.set(1)}
      onHoverEnd={() => isHovered.set(0)}
      onFocus={() => isHovered.set(1)}
      onBlur={() => isHovered.set(0)}
      onClick={onClick}
      className={`dock-item ${className}`}
      tabIndex={0}
      role="button"
      aria-haspopup="true"
      aria-label={label}
      onKeyDown={handleKeyDown}
    >
      {Children.map(children, child =>
        React.isValidElement(child) ? cloneElement(child as React.ReactElement<{ isHovered?: typeof isHovered }>, { isHovered }) : child
      )}
    </motion.div>
  );
}

function DockLabel({
  children,
  className = '',
  direction = 'horizontal',
  ...rest
}: {
  children: React.ReactNode;
  className?: string;
  direction?: 'horizontal' | 'vertical';
  isHovered?: ReturnType<typeof useMotionValue<number>>;
}) {
  const { isHovered } = rest;
  const [isVisible, setIsVisible] = useState(false);

  useEffect(() => {
    if (!isHovered) return;
    const unsubscribe = isHovered.on('change', latest => {
      setIsVisible(latest === 1);
    });
    return () => unsubscribe();
  }, [isHovered]);

  return (
    <AnimatePresence>
      {isVisible && (
        <motion.div
          initial={direction === 'vertical' ? { opacity: 0, x: 0 } : { opacity: 0, y: 0 }}
          animate={direction === 'vertical' ? { opacity: 1, x: 6 } : { opacity: 1, y: -10 }}
          exit={direction === 'vertical' ? { opacity: 0, x: 0 } : { opacity: 0, y: 0 }}
          transition={{ duration: 0.2 }}
          className={`dock-label ${direction === 'vertical' ? 'dock-label-vertical' : ''} ${className}`}
          role="tooltip"
          style={direction === 'vertical' ? { y: '-50%' } : { x: '-50%' }}
        >
          {children}
        </motion.div>
      )}
    </AnimatePresence>
  );
}

function DockIcon({ children, className = '' }: { children: React.ReactNode; className?: string }) {
  return <div className={`dock-icon ${className}`}>{children}</div>;
}

export interface DockProps {
  items: DockItemData[];
  className?: string;
  spring?: SpringOptions;
  magnification?: number;
  distance?: number;
  panelHeight?: number;
  dockHeight?: number;
  baseItemSize?: number;
  direction?: 'horizontal' | 'vertical';
  orientation?: 'horizontal' | 'vertical';
}

export default function Dock({
  items,
  className = '',
  spring = { mass: 0.1, stiffness: 150, damping: 12 },
  magnification = 70,
  distance = 200,
  panelHeight = 68,
  dockHeight = 256,
  baseItemSize = 50,
  direction: propDirection,
  orientation
}: DockProps) {
  const direction = propDirection || orientation || 'horizontal';
  const mousePos = useMotionValue(Infinity);
  const isHovered = useMotionValue(0);

  const maxDimension = useMemo(
    () => (direction === 'vertical' ? panelHeight : Math.max(dockHeight, magnification + magnification / 2 + 4)),
    [magnification, dockHeight, direction, panelHeight]
  );
  const dimensionRow = useTransform(isHovered, [0, 1], [panelHeight, maxDimension]);
  const dynamicDimension = useSpring(dimensionRow, spring);

  return (
    <motion.div
      style={
        direction === 'vertical'
          ? { width: '100%', scrollbarWidth: 'none' }
          : { height: dynamicDimension, scrollbarWidth: 'none' }
      }
      className={`dock-outer ${direction === 'vertical' ? 'dock-outer-vertical' : ''}`}
    >
      <motion.div
        onMouseMove={e => {
          isHovered.set(1);
          mousePos.set(direction === 'vertical' ? e.clientY : e.pageX);
        }}
        onMouseLeave={() => {
          isHovered.set(0);
          mousePos.set(Infinity);
        }}
        className={`dock-panel ${direction === 'vertical' ? 'dock-panel-vertical' : ''} ${className}`}
        style={direction === 'vertical' ? { minWidth: panelHeight } : { height: panelHeight }}
        role="toolbar"
        aria-label="Application dock"
      >
        {items.map((item, index) => (
          <DockItem
            key={index}
            onClick={item.onClick}
            className={item.className}
            mousePos={mousePos}
            spring={spring}
            distance={distance}
            magnification={magnification}
            baseItemSize={baseItemSize}
            label={item.label}
            direction={direction}
          >
            <DockIcon>{item.icon}</DockIcon>
            <DockLabel direction={direction}>{item.label}</DockLabel>
          </DockItem>
        ))}
      </motion.div>
    </motion.div>
  );
}
