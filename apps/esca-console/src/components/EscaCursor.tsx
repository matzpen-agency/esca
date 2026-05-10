import React, { useEffect, useState, useRef } from 'react';

export const EscaCursor: React.FC = () => {
  const cursorRef = useRef<HTMLDivElement>(null);
  const [isPointer, setIsPointer] = useState(false);
  const lastTarget = useRef<EventTarget | null>(null);

  useEffect(() => {
    const handleMouseMove = (e: MouseEvent) => {
      // Direct DOM update for zero React render lag
      if (cursorRef.current) {
        cursorRef.current.style.transform = `translate3d(${e.clientX}px, ${e.clientY}px, 0)`;
      }
      
      // Only check for pointer state if the target changed to save CPU
      if (e.target !== lastTarget.current) {
        lastTarget.current = e.target;
        const target = e.target as HTMLElement;
        if (!target) return;

        const isPointerElement = 
          target.tagName === 'A' || 
          target.tagName === 'BUTTON' ||
          target.closest('button') ||
          target.closest('a') ||
          window.getComputedStyle(target).cursor === 'pointer';
          
        setIsPointer(!!isPointerElement);
      }
    };

    window.addEventListener('mousemove', handleMouseMove, { passive: true });
    return () => window.removeEventListener('mousemove', handleMouseMove);
  }, []);

  return (
    <div
      className="pointer-events-none fixed inset-0 z-[9999] overflow-hidden"
      aria-hidden="true"
    >
      {/* Outer container for position (no delay) */}
      <div
        ref={cursorRef}
        className="absolute top-0 left-0"
        style={{
          transform: `translate3d(-100px, -100px, 0)`,
          willChange: 'transform',
        }}
      >
        {/* Glow effect (has transition for scale/opacity) */}
        <div
          className={`absolute -translate-x-1/2 -translate-y-1/2 rounded-full transition-all duration-300 ease-out ${
            isPointer ? 'scale-150 opacity-100' : 'scale-100 opacity-60'
          }`}
          style={{
            width: '120px',
            height: '120px',
            background: 'radial-gradient(circle, rgba(253, 224, 71, 0.25) 0%, rgba(253, 224, 71, 0.1) 45%, transparent 70%)',
            filter: 'blur(8px)',
          }}
        />
        
        {/* The "Esca" bulb (no delay) */}
        <div
          className="absolute -translate-x-1/2 -translate-y-1/2 rounded-full"
          style={{
            width: '6px',
            height: '6px',
            backgroundColor: '#fde047',
            boxShadow: '0 0 15px 4px rgba(253, 224, 71, 0.8), 0 0 30px 10px rgba(253, 224, 71, 0.4)',
          }}
        />
      </div>
    </div>
  );
};
