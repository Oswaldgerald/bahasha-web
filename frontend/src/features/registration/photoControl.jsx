import React, { useEffect, useRef, useState } from "react";
import { Camera } from "lucide-react";
import { IMAGE_TYPES, WRONG_TYPE, dimensionProblem, fileProblem } from "./photoRules";

function PhotoPreview({ url, onLoad, onError }) {
    if (!url) return <Camera aria-hidden="true" />;
    return <img src={url} alt="" onLoad={onLoad} onError={onError} />;
}

export function FileControl({ state }) {
    const input = useRef(null);
    const [preview, setPreview] = useState("");
    const [problem, setProblem] = useState("");
    useEffect(() => () => {
        if (preview) URL.revokeObjectURL(preview);
    }, [preview]);

    function refuse(message) {
        if (!message) return;
        input.current.value = "";
        setPreview("");
        setProblem(message);
    }

    function choose({ target }) {
        const file = target.files?.[0];
        setProblem("");
        setPreview(file ? URL.createObjectURL(file) : "");
        if (file) refuse(fileProblem(file));
    }

    return <>
        <label className="reg-upload reg-ripple" data-filled={Boolean(preview)}>
            <span className="reg-upload-avatar">
                <PhotoPreview url={preview} onLoad={({ target }) => refuse(dimensionProblem(target))}
                    onError={() => refuse(WRONG_TYPE)} />
            </span>
            <span className="reg-upload-text">
                <strong>{preview ? "Change photo" : "Add a photo"}<span lang="sw"> · Ongeza picha</span></strong>
                <small>JPEG, PNG, or WebP (up to 5 MB).</small>
            </span>
            <input {...state.props} ref={input} type="file" className="reg-upload-input" accept={IMAGE_TYPES.join(",")}
                onChange={choose} />
        </label>
        {problem && <p className="reg-photo-problem" role="alert">{problem}</p>}
    </>;
}
