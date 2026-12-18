import React, { useLayoutEffect, useRef, useState } from "react";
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

function LoginForm({ config }) {
    const [visible, setVisible] = useState(false);

    return (
        <form method="post" className="auth-form">
            <input type="hidden" name="csrfmiddlewaretoken" value={config.csrfToken} />
            <input type="hidden" name="next" value={config.nextUrl} />
            <div className="auth-field">
                <label htmlFor="id_username">Username <span lang="sw">Jina la mtumiaji</span></label>
                <div className="auth-input-wrap">
                    <Icon name="user" />
                    <input id="id_username" name="username" defaultValue={config.username} autoComplete="username" autoCapitalize="none" required />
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
                    <input id="id_remember_me" type="checkbox" name="remember_me" defaultChecked={config.rememberMe} />
                    <span>Keep me signed in</span>
                </label>
                <a href={config.resetUrl}>Forgot password?</a>
            </div>
            <button type="submit" className="btn-primary auth-submit">
                <span>Sign in</span><Icon name="arrow-right" />
            </button>
        </form>
    );
}

const root = document.getElementById("react-login");
const data = document.getElementById("login-data");
if (root && data) {
    const config = JSON.parse(data.textContent);
    // Preserve credentials filled by a password manager before the bundle loaded.
    const fallback = root.querySelector("form");
    config.username = fallback.elements.username.value;
    config.rememberMe = fallback.elements.remember_me.checked || config.rememberMe;
    if (!fallback.elements.password.value) createRoot(root).render(<LoginForm config={config} />);
}
