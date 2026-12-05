"use client";

import React from "react";
import { motion } from "framer-motion";
import { Sparkles, ArrowRight } from "lucide-react";

interface AriaAdvisorCardProps {
  onOpenAriaChat: () => void;
}

export const AriaAdvisorCard: React.FC<AriaAdvisorCardProps> = ({ onOpenAriaChat }) => {
  return (
    <motion.div
      whileHover={{ y: -2 }}
      className="relative p-5 sm:p-6 rounded-[22px] bg-[#0c1410] border border-[#16271e] hover:border-[#213b2c] transition-all overflow-hidden flex flex-col justify-between shadow-sm group"
    >
      {/* Ambient background glow */}
      <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-48 h-48 bg-[#9be8ba]/10 rounded-full blur-3xl pointer-events-none" />

      <div>
        {/* Header Tag */}
        <div className="flex items-center justify-between mb-3 relative z-10">
          <div className="flex items-center gap-2">
            <span className="w-1.5 h-1.5 rounded-full bg-[#9be8ba] animate-pulse" />
            <span className="text-[11px] font-semibold tracking-wider text-[#9be8ba] uppercase">
              ORION · FINORA INTELLIGENCE ENGINE
            </span>
          </div>
          <span className="px-2 py-0.5 rounded-full text-[10px] font-medium bg-[#13241b] text-[#9be8ba] border border-[#1f3a2c]">
            Online · Ready
          </span>
        </div>

        {/* Hologram Chamber */}
        <div className="relative my-3 h-36 flex items-center justify-center overflow-hidden z-10">
          {/* Hologram Scan Ring at Base */}
          <div className="absolute bottom-2 w-28 h-8 rounded-full border border-[#9be8ba]/40 bg-[#9be8ba]/10 shadow-[0_0_20px_rgba(155,232,186,0.3)] transform -rotate-x-60" />
          <div className="absolute bottom-3 w-16 h-4 rounded-full border border-[#9be8ba]/60 bg-[#9be8ba]/20 blur-[1px]" />

          {/* Hologram Avatar Graphic */}
          <div className="relative z-10 flex flex-col items-center animate-aria-breath">
            <img
              src="/aria_hologram.png"
              alt="ORION Digital AI Hologram"
              className="h-28 object-contain filter drop-shadow-[0_0_15px_rgba(155,232,186,0.4)]"
            />
          </div>

          {/* Ambient Vertical Scan Rays */}
          <div className="absolute inset-0 bg-gradient-to-t from-[#0c1410] via-transparent to-transparent pointer-events-none" />
        </div>

        {/* Insight Preview Text */}
        <div className="relative z-10 text-xs text-[#788f82] leading-relaxed">
          <p className="line-clamp-2">
            <strong className="text-white font-medium">ORION · FINORA Intelligence Engine:</strong> Your intelligent financial companion.
          </p>
        </div>
      </div>

      {/* Button */}
      <div className="mt-4 pt-3 border-t border-[#14231b] relative z-10">
        <button
          onClick={onOpenAriaChat}
          className="w-full py-2.5 px-3 rounded-full bg-[#13241b] hover:bg-[#192f23] text-[#9be8ba] hover:text-[#baf5d3] border border-[#1f3a2c] text-xs font-semibold transition-all flex items-center justify-center gap-2 cursor-pointer shadow-[0_0_12px_-2px_rgba(155,232,186,0.15)]"
        >
          <Sparkles className="w-3.5 h-3.5" />
          <span>Review with ORION</span>
          <ArrowRight className="w-3.5 h-3.5" />
        </button>
      </div>
    </motion.div>
  );
};
