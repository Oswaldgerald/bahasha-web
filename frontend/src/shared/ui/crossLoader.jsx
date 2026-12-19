import React from "react";

export function CrossLoader({ className = "cross-loader-inline" }) {
    return <span className={`cross-loader ${className}`} aria-hidden="true" />;
}

export function BusyIcon({ busy, icon: Icon }) {
    if (busy) return <CrossLoader />;
    return <Icon aria-hidden="true" />;
}
