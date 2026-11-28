// SPDX-FileCopyrightText: Copyright (c) 2026, NVIDIA CORPORATION & AFFILIATES.
// All rights reserved.
// SPDX-License-Identifier: Apache-2.0

import { expect, it } from 'vitest';
import { analyticsToCsv } from '@/components/analyticsPage/export-csv';
import { Role } from '@/enums/auth';
import { csvField } from './csv';

it.each(['=1+2', '+SUM(A1:A2)', '-12', '@SUM(A1)', ' =2', '\t=1', '\r=1', '\n=1', '＝2'])(
	'exports untrusted %j as spreadsheet text',
	(value) => {
		const cell = csvField(value).replace(/^"|"$/g, '').replaceAll('""', '"');
		expect(cell).toBe("'" + value);
	},
);
it('preserves numeric negatives, empty cells, and CSV delimiters', () => {
	expect([csvField(-12), csvField(null), csvField('a,"b"\nc')]).toEqual([
		'-12',
		'',
		'"a,""b""\nc"',
	]);
});

it('neutralizes every untrusted column in an analytics download', () => {
	const csv = analyticsToCsv([
		{
			id: 'row-1',
			user: { id: 'tester', email: 'test@example.test', name: '=name', role: Role.Viewer },
			source: '+source',
			question: '@question',
			response: '-response',
			sql: '=sql',
			question_timestamp: '2026-11-07T00:00:00Z',
			response_timestamp: null,
		},
	]);
	expect(csv.split('\r\n')[1]).toMatch(/,'=name,'\+source,'@question,'-response,'=sql$/);
});
