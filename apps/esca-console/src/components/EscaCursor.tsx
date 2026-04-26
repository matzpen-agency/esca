import React, { useEffect, useState } from 'react';

export const EscaCursor: React.FC = () => {
  const [position, setPosition] = useState({ x: -100, y: -100 });
  const [isPointer, setIsPointer] = useState(false);

  useEffect(() => {
    const handleMouseMove = (e: MouseEvent) => {
      setPosition({ x: e.clientX, y: e.clientY });
      
      const target = e.target as HTMLElement;
      // Check if we are over a pointer element
      setIsPointer(
        window.getComputedStyle(target).cursor === 'pointer' || 
        target.tagName === 'A' || 
        target.tagName === 'BUTTON'
      );
    };

    window.addEventListener('mousemove', handleMouseMove);
    return () => window.removeEventListener('mousemove', handleMouseMove);
  }, []);

  return (
    <div
      className="pointer-events-none fixed inset-0 z-[9999] overflow-hidden"
      aria-hidden="true"
    >
      {/* Outer container for position (no delay) */}
      <div
        className="absolute top-0 left-0"
        style={{
          transform: `translate3d(${position.x}px, ${position.y}px, 0)`,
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
