import { useEffect } from "react";

const RIPPLE_SCALE = 2;
const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

function isInactive(host) {
    return reducedMotion.matches || host.matches(":disabled, :has(input:disabled)");
}

function spawnRipple(event) {
    const host = event.target.closest?.(".reg-ripple");
    if (!host || isInactive(host)) return;
    const rect = host.getBoundingClientRect();
    const size = Math.max(rect.width, rect.height) * RIPPLE_SCALE;
    const wave = document.createElement("span");
    wave.className = "reg-ripple-wave";
    wave.style.width = `${size}px`;
    wave.style.height = `${size}px`;
    wave.style.left = `${event.clientX - rect.left - size / RIPPLE_SCALE}px`;
    wave.style.top = `${event.clientY - rect.top - size / RIPPLE_SCALE}px`;
    wave.addEventListener("animationend", () => wave.remove(), { once: true });
    host.append(wave);
}

export function useRipple(ref) {
    useEffect(() => {
        const root = ref.current;
        root?.addEventListener("pointerdown", spawnRipple);
        return () => root?.removeEventListener("pointerdown", spawnRipple);
    }, [ref]);
}
