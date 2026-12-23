import React, {useEffect, useRef, useState} from "react";
import {
    Bell, CalendarCog, CalendarDays, CalendarRange, ChartNoAxesCombined,
    CalendarCheck2, ChevronDown, Church, ContactRound, FileSpreadsheet, FileUp, HandCoins, KeyRound, Landmark,
    LayoutDashboard, LogOut, Menu, Music, PanelLeftClose, PanelLeftOpen,
    ReceiptText, ScrollText, Settings, ShieldCheck, Tags, Target,
    UserCheck, UserRound, UsersRound,
} from "lucide-react";

const icons = {
    bell: Bell, "calendar-check-2": CalendarCheck2, "calendar-cog": CalendarCog, "calendar-days": CalendarDays,
    "calendar-range": CalendarRange, "chart-no-axes-combined": ChartNoAxesCombined,
    "contact-round": ContactRound, "file-spreadsheet": FileSpreadsheet, "file-up": FileUp,
    "hand-coins": HandCoins, landmark: Landmark,
    "layout-dashboard": LayoutDashboard, music: Music, "receipt-text": ReceiptText,
    "scroll-text": ScrollText, settings: Settings, "shield-check": ShieldCheck,
    tags: Tags, target: Target, "user-check": UserCheck, "users-round": UsersRound,
    "user-round": UserRound, "key-round": KeyRound,
};

function readPreference(key, fallback) {
    try {
        return JSON.parse(localStorage.getItem(key)) ?? fallback;
    } catch {
        return fallback;
    }
}

function savePreference(key, value) {
    try {
        localStorage.setItem(key, JSON.stringify(value));
    } catch {
        // Controls still work when storage is unavailable.
    }
}

function SignOut({url, sidebar = false}) {
    const csrfToken = document.querySelector("#staff-csrf input").value;
    return <form method="post" action={url} className={sidebar ? "sidebar-logout" : "account-dropdown-logout"}>
        <input type="hidden" name="csrfmiddlewaretoken" value={csrfToken} />
        <button type="submit" className={sidebar ? "sidebar-action" : undefined}
            data-label={sidebar ? "Logout" : undefined} aria-label="Sign out">
            <LogOut aria-hidden="true" /><span className={sidebar ? "nav-label" : undefined}>
                {sidebar ? "Logout" : "Sign Out"}
            </span>
        </button>
    </form>;
}

function AccountMenu({user, urls}) {
    const [open, setOpen] = useState(false);
    const menu = useRef(null);
    const trigger = useRef(null);
    const avatar = user.picture_url ? <img src={user.picture_url} alt="" /> : user.name.slice(0, 1).toUpperCase();
    useEffect(() => {
        if (!open) return;
        function dismiss(event) {
            if (!menu.current.contains(event.target)) setOpen(false);
        }
        function escape(event) {
            if (event.key === "Escape") {
                setOpen(false);
                trigger.current.focus();
            }
        }
        document.addEventListener("pointerdown", dismiss);
        document.addEventListener("keydown", escape);
        return () => {
            document.removeEventListener("pointerdown", dismiss);
            document.removeEventListener("keydown", escape);
        };
    }, [open]);
    return <div ref={menu} className={`account-menu${open ? " is-open" : ""}`}>
        <button ref={trigger} type="button" className="account-menu-trigger" aria-label="Account menu"
            aria-controls="account-dropdown" aria-expanded={open} onClick={() => setOpen(!open)}>
            <span className="account-trigger-identity"><strong>{user.name}</strong>
                <small>{user.primary_role}{user.roles.length > 1 ? ` +${user.roles.length - 1}` : ""}</small>
            </span>
            <span className="user-avatar" aria-hidden="true">{avatar}</span>
            <ChevronDown aria-hidden="true" />
        </button>
        <div className="account-dropdown" id="account-dropdown" hidden={!open}>
            <div className="account-dropdown-header">
                <span className="user-avatar user-avatar-large" aria-hidden="true">{avatar}</span>
                <div className="account-identity"><strong>{user.name}</strong>
                    <span className="account-role-labels">{user.roles.join(", ")}</span>
                </div>
            </div>
            <div className="account-dropdown-links">
                <a href={urls.profile}><UserRound aria-hidden="true" /> My Profile</a>
                <a href={urls.change_password}><KeyRound aria-hidden="true" /> Change Password</a>
            </div>
            <SignOut url={urls.logout} />
        </div>
    </div>;
}

export function StaffShell({session, page, flash, pendingUrl, navigate, main, children}) {
    const [drawer, setDrawer] = useState(false);
    const [mobile, setMobile] = useState(() => window.matchMedia("(max-width: 760px)").matches);
    const [collapsed, setCollapsed] = useState(() => readPreference("bahasha-sidebar-collapsed", false));
    const [sections, setSections] = useState(() => {
        const saved = readPreference("bahasha-collapsed-sections", []);
        return Array.isArray(saved) ? saved : [];
    });
    const toggle = useRef(null);
    const close = useRef(null);
    const PageIcon = icons[page.icon] ?? Landmark;

    function dismissDrawer() {
        setDrawer(false);
        requestAnimationFrame(() => toggle.current?.focus());
    }

    useEffect(() => {
        const query = window.matchMedia("(max-width: 760px)");
        function reset() {
            setMobile(query.matches);
            setDrawer(false);
        }
        query.addEventListener("change", reset);
        return () => query.removeEventListener("change", reset);
    }, []);

    useEffect(() => {
        if (!drawer) return;
        close.current.focus();
        function escape(event) {
            if (event.key === "Escape") {
                dismissDrawer();
            }
        }
        document.addEventListener("keydown", escape);
        return () => document.removeEventListener("keydown", escape);
    }, [drawer]);

    function toggleSection(id, closed) {
        const next = closed ? sections.filter(key => key !== id) : [...sections, id];
        setSections(next);
        savePreference("bahasha-collapsed-sections", next);
    }

    return <div className={`staff-shell${collapsed ? " sidebar-collapsed" : ""}${drawer ? " navigation-open" : ""}`}>
        <button ref={close} type="button" tabIndex={drawer ? 0 : -1} className="sidebar-backdrop"
            aria-label="Close menu" onClick={dismissDrawer} />
        <nav className="sidebar" id="main-navigation" aria-label="Main navigation" inert={mobile && !drawer}>
            <div className="sidebar-brand">
                <span className="sidebar-brand-mark"><Church aria-hidden="true" /></span>
                <span className="sidebar-brand-name">Bahasha</span>
                <button type="button" className="sidebar-collapse" aria-controls="main-navigation"
                    aria-expanded={!collapsed} title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
                    aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"} onClick={() => {
                        setCollapsed(!collapsed);
                        savePreference("bahasha-sidebar-collapsed", !collapsed);
                    }}>
                    <PanelLeftClose className="collapse-icon" aria-hidden="true" />
                    <PanelLeftOpen className="expand-icon" aria-hidden="true" />
                </button>
            </div>
            <div className="sidebar-scroll">
                {session.navigation.map(group => {
                    const id = `nav-${group.key}`;
                    const active = group.links.some(link => link.key === page.key);
                    const closed = !active && sections.includes(id);
                    return <div className={`nav-group${closed ? " is-collapsed" : ""}`} key={id}>
                        <button type="button" className="nav-group-toggle" aria-controls={id}
                            aria-expanded={!closed} aria-disabled={active || undefined}
                            onClick={() => !active && toggleSection(id, closed)}>
                            <span>{group.label}</span><ChevronDown aria-hidden="true" />
                        </button>
                        <div className="nav-group-items" id={id}>
                            {group.links.map(link => {
                                const Icon = icons[link.icon];
                                const current = link.key === page.key;
                                return <a key={link.key} href={link.href} aria-label={link.label} data-label={link.label}
                                    className={current ? "active" : undefined} aria-current={current ? "page" : undefined}
                                    data-pending={pendingUrl === link.href || undefined}
                                    onClick={event => {
                                        if (link.key === "admin:index" || event.button !== 0 || event.metaKey ||
                                            event.ctrlKey || event.shiftKey || event.altKey || event.defaultPrevented) return;
                                        event.preventDefault();
                                        if (drawer) dismissDrawer();
                                        navigate(link.href);
                                    }}>
                                    <Icon aria-hidden="true" />
                                    {link.caption ? <span className="nav-label nav-label-bilingual">
                                        <strong>{link.label}</strong><small lang="sw">{link.caption}</small>
                                    </span> : <span className="nav-label">{link.label}</span>}
                                </a>;
                            })}
                        </div>
                    </div>;
                })}
            </div>
            <SignOut url={session.urls.logout} sidebar />
        </nav>
        <div className="content" inert={mobile && drawer}>
            <header className="topbar">
                <button ref={toggle} type="button" className="sidebar-toggle" aria-controls="main-navigation"
                    aria-expanded={drawer} aria-label="Open menu" onClick={() => setDrawer(true)}>
                    <Menu aria-hidden="true" />
                </button>
                <div className="topbar-page-title" data-page-title={page.title}>
                    <span className="topbar-context-icon"><PageIcon aria-hidden="true" /></span>
                    <span className="topbar-title-copy">
                        <small>{session.workspace?.name ?? (session.capabilities.system_admin ? "All churches" : "Bahasha workspace")}</small>
                        <strong>{page.title}</strong>
                    </span>
                </div>
                <AccountMenu user={session.user} urls={session.urls} />
            </header>
            {flash.length > 0 && <div className="flash-stack" role="status">
                {flash.map(({tags, text}, index) => <div key={index} className={`flash-message ${tags || "info"}`}>
                    {text}
                </div>)}
            </div>}
            <main className="page-content" ref={main} tabIndex={-1} aria-busy={Boolean(pendingUrl)}>{children}</main>
            <footer className="site-footer">
                <div className="footer-brand">
                    <span className="footer-mark"><Church aria-hidden="true" /></span>
                    <div><strong>Bahasha System</strong><span>Membership and contribution management</span></div>
                </div>
                <div className="footer-meta"><p>&copy; {new Date().getFullYear()} KKKT</p></div>
            </footer>
        </div>
    </div>;
}
