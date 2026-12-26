import React, {useEffect, useLayoutEffect, useRef, useState} from "react";
import {createRoot} from "react-dom/client";
import {Accounts} from "../features/accounts/accounts";
import {Configuration} from "../features/church-configuration/configuration";
import {ContributionScreen} from "../features/contributions/contributionScreen";
import {Dashboard} from "../features/dashboard/dashboard";
import {Finance} from "../features/finance-setup/finance";
import {Members} from "../features/members/members";
import {MemberScreen} from "../features/members/memberScreen";
import {Records} from "../features/records/records";
import {Reporting} from "../features/reporting/reporting";
import {staffRequest} from "../shared/api/staffRequest";
import {StaffShell} from "./shell";

const screens = {
    accounts: Accounts, configuration: Configuration, contributionScreen: ContributionScreen,
    dashboard: Dashboard, finance: Finance, members: Members, memberScreen: MemberScreen,
    records: Records, reporting: Reporting,
};
const root = document.getElementById("staff-root");
const marker = document.getElementById("staff-style-boundary");

function readPage(source, href) {
    const config = {...source.getElementById("staff-root")?.dataset};
    if (!Object.hasOwn(screens, config.screen)) return null;
    const styles = Array.from(source.querySelectorAll("link[data-staff-style]"), link => {
        const url = new URL(link.getAttribute("href"), href);
        if (url.origin !== window.location.origin) throw new Error("Unexpected stylesheet origin");
        return url.href;
    });
    const flash = Array.from(source.querySelector("#staff-messages")?.content.children ?? [],
        item => ({tags: item.dataset.tags, text: item.textContent}));
    return {
        config, href, title: source.title, styles, flash,
        csrf: source.querySelector("#staff-csrf input")?.value,
    };
}

function sectionKey(config, session, href) {
    const path = new URL(href).pathname;
    const match = session.navigation.flatMap(group => group.links)
        .find(link => new URL(link.href, href).pathname === path);
    if (match) return match.key;
    switch (config.screen) {
        case "memberScreen": return "web_members";
        case "accounts": return ["profile", "password"].includes(config.mode) ? "web_profile" : "web_users";
        case "contributionScreen": return "web_contributions";
        case "configuration": return {church: "web_churches", group: "web_church_groups", jumuiya: "web_jumuiya"}[config.kind];
        case "finance": return {"financial-years": "web_financial_years", categories: "web_categories",
            weeks: "web_contribution_weeks", "annual-targets": "web_annual_targets"}[config.kind];
        case "reporting": return config.mode === "compose" ? "web_notifications" : undefined;
    }
}

async function stageStyles(hrefs, signal) {
    const previous = Array.from(document.querySelectorAll("link[data-staff-style]"));
    if (previous.map(link => link.href).join() === hrefs.join()) return;
    const next = hrefs.map(href => {
        const link = document.createElement("link");
        link.rel = "stylesheet";
        link.href = href;
        link.media = "not all";
        return link;
    });
    const remove = () => next.forEach(link => link.remove());
    signal.addEventListener("abort", remove, {once: true});
    try {
        await Promise.all(next.map(link => new Promise((resolve, reject) => {
            link.onload = resolve;
            link.onerror = reject;
            signal.addEventListener("abort", resolve, {once: true});
            marker.before(link);
        })));
    } catch (error) {
        remove();
        throw error;
    } finally {
        signal.removeEventListener("abort", remove);
    }
    if (signal.aborted) return;
    // Keep the destination's original cascade without applying it to the old screen.
    return () => {
        previous.forEach(link => link.remove());
        next.forEach(link => {
            link.dataset.staffStyle = "";
            link.media = "all";
        });
    };
}

const initial = readPage(document, window.location.href);

function StaffApp() {
    const [screen, setScreen] = useState(initial);
    const [session, setSession] = useState(null);
    const [error, setError] = useState("");
    const [attempt, setAttempt] = useState(0);
    const [pendingUrl, setPendingUrl] = useState("");
    const main = useRef(null);
    const request = useRef(null);
    const current = useRef(initial);

    useEffect(() => {
        const controller = new AbortController();
        const {signal} = controller;
        staffRequest(initial.config.sessionUrl, {signal})
            .then(data => {if (!signal.aborted) setSession(data);})
            .catch(failure => {if (!signal.aborted) setError(failure.message);});
        return () => controller.abort();
    }, [attempt]);

    async function refreshSession() {
        const data = await staffRequest(current.current.config.sessionUrl);
        setSession(data);
    }

    async function navigate(href, fromHistory = false) {
        const target = new URL(href, window.location.href);
        if (target.origin !== window.location.origin) return;
        request.current?.abort();
        request.current = null;
        if (target.href === current.current.href) {
            setPendingUrl("");
            return;
        }
        const controller = new AbortController();
        request.current = controller;
        const {signal} = controller;
        setPendingUrl(target.pathname + target.search);
        try {
            const response = await fetch(target, {signal, redirect: "manual", headers: {Accept: "text/html"}});
            if (!response.ok || !response.headers.get("Content-Type")?.includes("text/html")) throw new Error();
            const doc = new DOMParser().parseFromString(await response.text(), "text/html");
            const destination = readPage(doc, target.href);
            if (!destination) throw new Error();
            if (signal.aborted) return;
            const applyStyles = await stageStyles(destination.styles, signal);
            if (signal.aborted) return;
            if (!fromHistory) window.history.pushState(null, "", target);
            document.title = destination.title;
            Object.assign(root.dataset, {loginUrl: destination.config.loginUrl});
            if (destination.csrf) document.querySelector("#staff-csrf input").value = destination.csrf;
            current.current = destination;
            setScreen({...destination, applyStyles});
        } catch {
            if (!signal.aborted) {
                if (fromHistory) window.location.reload();
                else window.location.assign(target.href);
            }
        } finally {
            if (request.current === controller) {
                request.current = null;
                setPendingUrl("");
            }
        }
    }

    useEffect(() => {
        const backOrForward = () => navigate(window.location.href, true);
        window.addEventListener("popstate", backOrForward);
        return () => {
            window.removeEventListener("popstate", backOrForward);
            request.current?.abort();
        };
    }, []);

    useLayoutEffect(() => {
        screen.applyStyles?.();
        if (screen !== initial) {
            window.scrollTo(0, 0);
            main.current?.focus({preventScroll: true});
        }
    }, [screen]);

    if (!session) return <main className="staff-bootstrap" role={error ? "alert" : "status"}>
        {error || "Loading workspace…"}
        {error && <button type="button" className="btn-secondary" onClick={() => {
            setError(""); setAttempt(attempt + 1);
        }}>Retry</button>}
    </main>;

    const {config, href, flash} = screen;
    const Screen = screens[config.screen];
    const page = {title: config.pageTitle, icon: config.pageIcon, key: sectionKey(config, session, href)};
    return <StaffShell {...{session, page, flash, pendingUrl, navigate, main}}>
        <Screen key={href} {...{config, session, refreshSession}} search={new URL(href).search} />
    </StaffShell>;
}

if (initial) createRoot(root).render(<StaffApp />);
