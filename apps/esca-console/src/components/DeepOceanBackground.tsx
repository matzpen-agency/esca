import React, { useMemo } from 'react';

export const DeepOceanBackground: React.FC = () => {
  const particles = useMemo(() => {
    return Array.from({ length: 40 }).map((_, i) => ({
      id: i,
      left: `${Math.random() * 100}%`,
      top: `${Math.random() * 100}%`,
      size: `${Math.random() * 3 + 1}px`,
      delay: `${Math.random() * 10}s`,
      duration: `${Math.random() * 20 + 10}s`,
      opacity: Math.random() * 0.5 + 0.2,
    }));
  }, []);

  const polygons = useMemo(() => {
    return Array.from({ length: 5 }).map((_, i) => ({
      id: i,
      left: `${Math.random() * 100}%`,
      top: `${Math.random() * 100}%`,
      size: `${Math.random() * 300 + 200}px`,
      rotate: `${Math.random() * 360}deg`,
      delay: `${Math.random() * 5}s`,
    }));
  }, []);

  return (
    <div className="fixed inset-0 -z-10 overflow-hidden bg-[#05080f]">
      {/* Deep blue gradient */}
      <div className="absolute inset-0 bg-gradient-to-b from-[#0a1224] via-[#05080f] to-[#020408]" />
      
      {/* Animated Polygons */}
      {polygons.map((p) => (
        <div
          key={p.id}
          className="absolute rounded-[40%] bg-blue-900/5 blur-[100px] animate-float"
          style={{
            left: p.left,
            top: p.top,
            width: p.size,
            height: p.size,
            transform: `rotate(${p.rotate})`,
            animationDelay: p.delay,
          }}
        />
      ))}

      {/* Marine Snow / Stars */}
      {particles.map((particle) => (
        <div
          key={particle.id}
          className="absolute rounded-full bg-blue-200/40 blur-[1px] animate-drift"
          style={{
            left: particle.left,
            top: particle.top,
            width: particle.size,
            height: particle.size,
            opacity: particle.opacity,
            animationDelay: particle.delay,
            animationDuration: particle.duration,
          }}
        />
      ))}
      
      {/* Subtle light beams from top */}
      <div className="absolute inset-0 bg-[radial-gradient(circle_at_50%_-20%,rgba(34,211,238,0.1),transparent_70%)]" />
    </div>
  );
};
