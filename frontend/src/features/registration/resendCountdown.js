import {useEffect, useState} from "react";

const SECOND = 1000;

/** Count down from the time a code was requested, even if the tab sleeps. */
export function useResendCountdown() {
    const [deadline, setDeadline] = useState(0);
    const [remaining, setRemaining] = useState(0);

    useEffect(() => {
        if (!deadline) return undefined;
        const timer = setInterval(() => {
            const seconds = Math.max(0, Math.ceil((deadline - Date.now()) / SECOND));
            setRemaining(seconds);
            if (!seconds) clearInterval(timer);
        }, SECOND);
        return () => clearInterval(timer);
    }, [deadline]);

    function start(seconds) {
        setRemaining(seconds);
        setDeadline(Date.now() + seconds * SECOND);
    }

    return [remaining, start];
}

export function sendButtonLabel(sending, remaining, requested) {
    if (sending) return "Sending...";
    if (remaining) return `Resend code in ${remaining}s`;
    return requested ? "Resend code by email" : "Send code by email";
}
