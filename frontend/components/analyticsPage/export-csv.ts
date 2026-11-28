// SPDX-FileCopyrightText: Copyright (c) 2024-2026, NVIDIA CORPORATION & AFFILIATES.
// All rights reserved.
// SPDX-License-Identifier: Apache-2.0

import { csvField } from '@/lib/csv';
import { formatDate } from '@/common/date';
import type { ConversationAnalytics } from '@/types/analytics';

const CSV_HEADERS = ['Timestamp', 'User', 'Source', 'Question', 'Reasoning', 'SQL'];

export const analyticsToCsv = (analytics: ConversationAnalytics[]) => {
	const lines = [
		CSV_HEADERS.join(','),
		...analytics.map((row) =>
			[
				formatDate(row.question_timestamp),
				row.user.name || row.user.email,
				row.source ?? '',
				row.question ?? '',
				row.response ?? '',
				row.sql ?? '',
			]
				.map(csvField)
				.join(','),
		),
	];
	return lines.join('\r\n');
};
