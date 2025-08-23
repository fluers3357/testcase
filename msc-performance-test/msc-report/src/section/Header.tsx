import React from 'react';
import { getTaskId } from '../common/env';
import './Header.css';

export function Header() {
    return (
        <header>
            <h1>
                MSC 性能测试报告-{getTaskId()}
            </h1>
        </header>
    );
}