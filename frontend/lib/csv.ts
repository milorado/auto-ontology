// SPDX-FileCopyrightText: Copyright (c) 2024-2026, NVIDIA CORPORATION & AFFILIATES.
// All rights reserved.
// SPDX-License-Identifier: Apache-2.0

/** Leading characters a spreadsheet may execute as a formula. */
const FORMULA_TRIGGER = /^(?:[\t\r\n]|\s*[=+\-@＝＋－＠])/;

/**
 * Serialize a cell to a CSV field: neutralize spreadsheet formula injection on
 * string cells (a leading `=`/`+`/`-`/`@` text becomes an inert `'`-prefixed
 * string), then quote per RFC 4180 when the field holds a comma, quote, or
 * newline. Numeric cells pass through so real negatives are never mangled.
 */
export function csvField(value: string | number | null): string {
	if (value == null) return '';
	let text = String(value);
	if (typeof value === 'string' && FORMULA_TRIGGER.test(text)) text = `'${text}`;
	if (/[",\n\r]/.test(text)) return `"${text.replace(/"/g, '""')}"`;
	return text;
}
