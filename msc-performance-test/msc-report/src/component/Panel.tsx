import { ReactNode } from "react";
import './Panel.scss';


export interface PanelProps {
    title: string;
    children?: ReactNode | undefined
}

export function BigPanel(props: PanelProps) {
    return (
        <div className="panel">
            <h2>{props.title}</h2>
            {props.children}
        </div>
    )
}