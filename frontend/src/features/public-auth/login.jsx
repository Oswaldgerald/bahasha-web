import React, { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";

function Icon({ name }) {
    const ref = useRef(null);
    useLayoutEffect(() => {
        const icon = document.createElement("i");
        icon.setAttribute("data-lucide", name);
        ref.current.replaceChildren(icon);
        window.lucide?.createIcons({ root: ref.current, attrs: { "stroke-width": 1.8 } });
    }, [name]);
    return <span className="react-auth-icon" aria-hidden="true" ref={ref} />;
}

const UNAVAILABLE = "Sign-in is unavailable. Refresh the page and try again.";
const UNREACHABLE = "Could not reach Bahasha. Check your connection and try again.";

function readResult(response) {
    const isJson = response.headers.get("content-type")?.includes("application/json");
    return isJson ? response.json() : {};
}

/** Submit the credentials and return either a redirect or an error message. */
async function requestSignIn(config, fields) {
    try {
        const response = await fetch(config.submitUrl, {
            method: "POST",
            headers: { "Content-Type": "application/json", "X-CSRFToken": config.csrfToken },
            body: JSON.stringify({
                username: fields.get("username"),
                password: fields.get("password"),
                remember_me: fields.has("remember_me"),
                next: config.nextUrl,
            }),
        });
        const result = await readResult(response);
        if (response.ok && result.redirect) return { redirect: result.redirect };
        return { error: result.error || UNAVAILABLE };
    } catch {
        return { error: UNREACHABLE };
    }
}

/** Run a callback when the browser's Back button restores this page from memory. */
function usePageRestored(onRestored) {
    useEffect(() => {
        const handlePageShow = event => {
            if (event.persisted) onRestored();
        };
        window.addEventListener("pageshow", handlePageShow);
        return () => window.removeEventListener("pageshow", handlePageShow);
    }, [onRestored]);
}

function LoginForm({ config }) {
    const [visible, setVisible] = useState(false);
    const [error, setError] = useState("");
    const [pending, setPending] = useState(false);
    const allowSignIn = useCallback(() => setPending(false), []);
    usePageRestored(allowSignIn);

    async function signIn(event) {
        event.preventDefault();
        if (pending) return;
        const fields = new FormData(event.currentTarget);
        setError("");
        setPending(true);
        const result = await requestSignIn(config, fields);
        if (result.redirect) {
            // Stay busy: the button must not look idle while the next page loads.
            window.location.assign(result.redirect);
            return;
        }
        setError(result.error);
        setPending(false);
    }

    return (
        <form method="post" className="auth-form" onSubmit={signIn}>
            {error && <p className="auth-alert auth-alert-error" role="alert">{error}</p>}
            <div className="auth-field">
                <label htmlFor="id_username">Username <span lang="sw">Jina la mtumiaji</span></label>
                <div className="auth-input-wrap">
                    <Icon name="user" />
                    <input id="id_username" name="username" autoComplete="username" autoCapitalize="none" required />
                </div>
            </div>
            <div className="auth-field">
                <label htmlFor="id_password">Password <span lang="sw">Nenosiri</span></label>
                <div className="auth-input-wrap">
                    <Icon name="lock-keyhole" />
                    <input id="id_password" name="password" type={visible ? "text" : "password"} autoComplete="current-password" required />
                    <button type="button" className="password-toggle" aria-label={visible ? "Hide password" : "Show password"} aria-pressed={visible} onClick={() => setVisible(!visible)}>
                        <Icon name={visible ? "eye-off" : "eye"} />
                    </button>
                </div>
            </div>
            <div className="auth-options">
                <label className="auth-checkbox" htmlFor="id_remember_me">
                    <input id="id_remember_me" type="checkbox" name="remember_me" />
                    <span>Keep me signed in</span>
                </label>
                <a href={config.resetUrl}>Forgot password?</a>
            </div>
            <button type="submit" className="btn-primary auth-submit" disabled={pending}>
                <span>{pending ? "Signing in..." : "Sign in"}</span><Icon name="arrow-right" />
            </button>
        </form>
    );
}

const root = document.getElementById("react-login");
const data = document.getElementById("login-data");
function LoginPage({ config }) {
    return <>
        <a className="btn-secondary auth-register-button" href={config.registerUrl}>
            <Icon name="user-plus" />
            <span lang="sw">Jisajili</span><span className="auth-register-translation">Register</span>
        </a>
        <main className="auth-shell">
            <section className="login-card" aria-labelledby="auth-title">
                <header className="auth-header">
                    <div className="login-mark"><Icon name="church" /></div>
                    <div>
                        <p className="auth-eyebrow">Bahasha</p>
                        <h1 id="auth-title">Welcome back</h1>
                        <p className="auth-subtitle">Sign in to your Bahasha account.</p>
                    </div>
                </header>
                <LoginForm config={config} />
            </section>
            <p className="auth-footer">Bahasha Church Contribution Management System</p>
        </main>
    </>;
}

if (root && data) createRoot(root).render(<LoginPage config={JSON.parse(data.textContent)} />);
