'use client';

import { useEffect, useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';

interface ScanReticleProps {
  duration?: number; // Duration in ms before hiding (default: 1000ms = 1s)
}

export function ScanReticle({ duration = 1000 }: ScanReticleProps) {
  const [visible, setVisible] = useState(true);

  useEffect(() => {
    const timer = setTimeout(() => {
      setVisible(false);
    }, duration);

    return () => clearTimeout(timer);
  }, [duration]);

  return (
    <AnimatePresence>
      {visible && (
        <motion.div
          initial={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.5 }}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/70"
        >
          <div className="relative">
            {/* Scan frame */}
            <div className="w-72 h-72 relative border-2 border-teal-500/30 rounded-2xl">
              {/* Corners */}
              <div className="absolute -top-0.5 -left-0.5 w-12 h-12 border-t-4 border-l-4 border-teal-500 rounded-tl-2xl" />
              <div className="absolute -top-0.5 -right-0.5 w-12 h-12 border-t-4 border-r-4 border-teal-500 rounded-tr-2xl" />
              <div className="absolute -bottom-0.5 -left-0.5 w-12 h-12 border-b-4 border-l-4 border-teal-500 rounded-bl-2xl" />
              <div className="absolute -bottom-0.5 -right-0.5 w-12 h-12 border-b-4 border-r-4 border-teal-500 rounded-br-2xl" />

              {/* Scanning line */}
              <motion.div
                initial={{ top: '10%' }}
                animate={{ top: ['10%', '85%', '10%'] }}
                transition={{
                  duration: 2,
                  repeat: Infinity,
                  ease: 'easeInOut',
                }}
                className="absolute left-[10%] right-[10%] h-0.5 bg-gradient-to-r from-transparent via-teal-500 to-transparent"
              />
            </div>

            {/* Text */}
            <motion.p
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: 0.3 }}
              className="text-white text-center mt-6 font-medium"
            >
              Loading AR Menu...
            </motion.p>
          </div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
