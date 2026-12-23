import { describe, expect, it, vi } from 'vitest';
import { render, screen, fireEvent, act } from '@testing-library/react';
import { I18nextProvider } from 'react-i18next';
import i18n from '../i18n';
import { RegisterSheetGrid, evaluateClientReconciliation } from '../components/RegisterSheetGrid';
import type { DailySheet } from '../types/api';

function buildFixtureSheet(): DailySheet {
  const mainBeats = [
    'Shift In-charge & Roznamcha',
    'CCTV Control Room',
    'Lock-up & Arrest Duty',
    'BUD PF 3',
    'BUD PF 1 & 2',
    'BUD PRS & C&A',
    'BUD Loop Line / FATKA POINT',
    'VGI PFs KYN Side & Siding',
    'VGI PFs KJT Side & Siding',
    'SHELL Station',
    'ABH-BUD Section',
    'BUD-SHELU Section / BUD-ABH Sectional Duty',
  ];
  const additionalBeats = [
    { beat_name: 'ABH Out Post ULNR STN', is_merged_shifts: false, is_outstation_list: false },
    { beat_name: 'Others-BB/etc/RA Raid', is_merged_shifts: false, is_outstation_list: false },
    { beat_name: 'Estb/RSMS/Misc', is_merged_shifts: false, is_outstation_list: false },
    { beat_name: 'Crime', is_merged_shifts: false, is_outstation_list: false },
    { beat_name: 'UT/Misc', is_merged_shifts: false, is_outstation_list: false },
    { beat_name: 'Court', is_merged_shifts: false, is_outstation_list: false },
    { beat_name: 'T C CHECKING', is_merged_shifts: false, is_outstation_list: false },
    { beat_name: 'Local Divyang Coach T/E', is_merged_shifts: true, is_outstation_list: false },
    { beat_name: 'T/E DUTY', is_merged_shifts: true, is_outstation_list: false },
    { beat_name: 'Out Stn & Others Duties', is_merged_shifts: true, is_outstation_list: true },
  ];

  return {
    id: 'sheet-1',
    post_id: 'post-1',
    post_code: 'BUD',
    post_name: 'BADLAPUR',
    duty_date: '2026-12-22',
    day_name: 'TUESDAY',
    status: 'draft',
    version: 1,
    current_revision_no: 0,
    reconciliation_warning: false,
    created_by: 'u-1',
    created_by_name: 'Demo Officer',
    submitted_by: null,
    submitted_by_name: null,
    submitted_at: null,
    excel_filename: null,
    excel_status: 'none',
    excel_error: null,
    excel_generated_at: null,
    created_at: '2026-12-22T06:00:00Z',
    updated_at: '2026-12-22T06:00:00Z',
    header_title: 'DUTY DEPLOYMENT OF RPF POST BADLAPUR',
    office_designation: 'IPF-BUD - HQ',
    night_shift_label: '19:00 TO 07:00',
    night_shift_date_label: '(21&22/12/2026)',
    morning_shift_label: '07:00 TO 15:00',
    evening_shift_label: '15:00 TO 23:00',
    duty_entries: [
      ...mainBeats.map((beat, idx) => ({
        section: 'main' as const,
        row_order: idx + 1,
        serial_label: String(idx + 1),
        beat_name: beat,
        beat_subtext: '',
        is_merged_shifts: false,
        is_outstation_list: false,
        shift_1_text: idx === 0 ? 'ASI Demo One' : '',
        shift_2_text: '',
        shift_3_text: '',
        merged_text: '',
        outstation_items: [],
      })),
      ...additionalBeats.map((row, idx) => ({
        section: 'additional' as const,
        row_order: 13 + idx,
        serial_label: '',
        beat_name: row.beat_name,
        beat_subtext: '',
        is_merged_shifts: row.is_merged_shifts,
        is_outstation_list: row.is_outstation_list,
        shift_1_text: '',
        shift_2_text: '',
        shift_3_text: '',
        merged_text: '',
        outstation_items: row.is_outstation_list
          ? [{ serial: '01', text: 'CT Demo Outstation' }]
          : [],
      })),
    ],
    rest_entries: Array.from({ length: 9 }, (_, i) => ({
      row_order: i + 1,
      serial_no: i + 1,
      employee_name: '',
      type_period: '',
      from_to: '',
    })),
    leave_entries: Array.from({ length: 9 }, (_, i) => ({
      row_order: i + 1,
      serial_no: i + 1,
      employee_name: '',
      type_period: '',
      from_to: '',
    })),
    sick_entries: Array.from({ length: 4 }, (_, i) => ({
      row_order: i + 1,
      serial_no: i + 1,
      employee_name: '',
      status_period: '',
      from_to: '',
    })),
    strength_entries: [
      { row_order: 1, particular_key: 'sanctioned', particular_label: 'Sanctioned', ipf: 1, si: 1, asi: 5, hc: 13, ct: 35, total: 55 },
      { row_order: 2, particular_key: 'present', particular_label: 'Present', ipf: 1, si: 1, asi: 4, hc: 11, ct: 26, total: 43 },
      { row_order: 3, particular_key: 'rest_cr', particular_label: 'R+CR', ipf: 0, si: 0, asi: 0, hc: 0, ct: 0, total: 0 },
      { row_order: 4, particular_key: 'leave', particular_label: 'Leave', ipf: 0, si: 0, asi: 1, hc: 1, ct: 5, total: 7 },
      { row_order: 5, particular_key: 'sick', particular_label: 'Sick', ipf: 0, si: 0, asi: 0, hc: 0, ct: 1, total: 1 },
      { row_order: 6, particular_key: 'os_absent', particular_label: 'OS/Absent', ipf: 0, si: 0, asi: 0, hc: 0, ct: 0, total: 0 },
      { row_order: 7, particular_key: 'total_present', particular_label: 'Total Present', ipf: 1, si: 1, asi: 3, hc: 10, ct: 20, total: 35 },
    ],
    revisions: [],
    reconciliation: { has_warning: false, warnings: [] },
  };
}

describe('RegisterSheetGrid', () => {
  it('renders complete register sections and translates static labels without altering manual entries', async () => {
    await i18n.changeLanguage('en');
    const fixture = buildFixtureSheet();
    const handleChange = vi.fn();

    render(
      <I18nextProvider i18n={i18n}>
        <RegisterSheetGrid
          sheet={fixture}
          editable={true}
          reconciliation={{ has_warning: false, warnings: [] }}
          onChangeSheet={handleChange}
        />
      </I18nextProvider>,
    );

    expect(screen.getByText('Shift In-charge & Roznamcha')).toBeInTheDocument();
    expect(screen.getByText('Rest + CR + GH')).toBeInTheDocument();
    expect(screen.getByText('LEAVE')).toBeInTheDocument();
    expect(screen.getByText('SICK / OVERSTAY')).toBeInTheDocument();
    expect(screen.getByDisplayValue('ASI Demo One')).toBeInTheDocument();

    // Switch to Hindi and Marathi
    await act(async () => {
      await i18n.changeLanguage('hi');
    });
    expect(await screen.findByText('शिफ्ट प्रभारी एवं रोजनामचा')).toBeInTheDocument();
    expect(screen.getByDisplayValue('ASI Demo One')).toBeInTheDocument();

    await act(async () => {
      await i18n.changeLanguage('mr');
    });
    expect(await screen.findByText('शिफ्ट प्रभारी व रोजनामचा')).toBeInTheDocument();
    expect(screen.getByDisplayValue('ASI Demo One')).toBeInTheDocument();

    // Typing updates cell state
    const input = screen.getByTestId('duty-1-s1');
    fireEvent.change(input, { target: { value: 'SI Updated Name' } });
    expect(handleChange).toHaveBeenCalled();

    await act(async () => {
      await i18n.changeLanguage('en');
    });
  });

  it('flags staff strength reconciliation discrepancy accurately', () => {
    const fixture = buildFixtureSheet();
    expect(evaluateClientReconciliation(fixture.strength_entries).has_warning).toBe(false);

    fixture.strength_entries[6].total = 99;
    const result = evaluateClientReconciliation(fixture.strength_entries);
    expect(result.has_warning).toBe(true);
    expect(result.warnings.length).toBeGreaterThan(0);
  });
});

import { useState } from 'react';
import { waitFor } from '@testing-library/react';
import { api } from '../services/api';

function ControlledSheetWrapper({ initialSheet }: { initialSheet: DailySheet }) {
  const [sheet, setSheet] = useState(initialSheet);
  return (
    <I18nextProvider i18n={i18n}>
      <RegisterSheetGrid
        sheet={sheet}
        editable={true}
        reconciliation={{ has_warning: false, warnings: [] }}
        onChangeSheet={setSheet}
      />
    </I18nextProvider>
  );
}

describe('Employee Detection & Floating Duty History Popover', () => {
  it('shows debounced partial name suggestions, opens 7-day history popup on selection, supports EN/HI/MR and Escape/reopen', async () => {
    await act(async () => {
      await i18n.changeLanguage('en');
    });

    const searchSpy = vi.spyOn(api, 'searchStaff').mockImplementation(async (q: string) => {
      if (q.toLowerCase().startsWith('pan')) {
        return [
          { id: 'emp-1', post_id: 'post-1', employee_code: 'DEMO-BUD-101', full_name: 'Pankaj Ram', rank: 'CT', is_demo_data: true },
          { id: 'emp-3', post_id: 'post-1', employee_code: 'DEMO-BUD-103', full_name: 'Pankaj Kumar', rank: 'HC', is_demo_data: true },
        ];
      }
      if (q.toLowerCase().includes('vikas')) {
        return [
          { id: 'emp-13', post_id: 'post-1', employee_code: 'DEMO-BUD-113', full_name: 'Vikas Nair', rank: 'CT', is_demo_data: true },
        ];
      }
      return [];
    });

    const histSpy = vi.spyOn(api, 'getStaffDutyHistory').mockImplementation(async (empId: string) => {
      if (empId === 'emp-13') {
        return {
          employee_id: 'emp-13',
          employee_code: 'DEMO-BUD-113',
          employee_name: 'Vikas Nair',
          rank: 'CT',
          reference_date: '2026-12-22',
          window_start: '2026-12-15',
          window_end: '2026-12-21',
          days: 7,
          has_history: false,
          is_demo_data: true,
          summary: {
            total_duty_days: 0,
            night_shifts: 0,
            morning_shifts: 0,
            evening_shifts: 0,
            rest_days: 0,
            leave_days: 0,
            sick_days: 0,
            outstation_days: 0,
          },
          records: [],
        };
      }
      return {
        employee_id: 'emp-1',
        employee_code: 'DEMO-BUD-101',
        employee_name: 'Pankaj Ram',
        rank: 'CT',
        reference_date: '2026-12-22',
        window_start: '2026-12-15',
        window_end: '2026-12-21',
        days: 7,
        has_history: true,
        is_demo_data: true,
        summary: {
          total_duty_days: 6,
          night_shifts: 2,
          morning_shifts: 2,
          evening_shifts: 2,
          rest_days: 1,
          leave_days: 0,
          sick_days: 0,
          outstation_days: 0,
        },
        records: [
          {
            duty_date: '2026-12-21',
            day_name: 'MONDAY',
            shift_category: 'morning',
            shift_label: '07:00 TO 15:00',
            duty_location: 'CCTV Control Room',
            status_key: 'assigned',
            detail_text: 'CT Pankaj Ram',
            crosses_midnight: false,
          },
        ],
      };
    });

    const fixture = buildFixtureSheet();
    render(<ControlledSheetWrapper initialSheet={fixture} />);

    // Type "Pan" into CCTV Morning cell
    const cctvMorning = screen.getByTestId('duty-2-s2') as HTMLTextAreaElement;
    fireEvent.focus(cctvMorning);
    fireEvent.change(cctvMorning, { target: { value: 'Pan', selectionStart: 3 } });

    await waitFor(() => {
      expect(screen.getByTestId('staff-suggestions-panel')).toBeInTheDocument();
    });
    expect(screen.getByText(/1\. Pankaj Ram/)).toBeInTheDocument();
    expect(screen.getByText(/2\. Pankaj Kumar/)).toBeInTheDocument();

    // Select Pankaj Ram
    fireEvent.mouseDown(screen.getByTestId('staff-suggestion-0'));

    await waitFor(() => {
      expect(screen.getByTestId('employee-history-popup')).toBeInTheDocument();
    });
    expect(screen.getByTestId('history-employee-name')).toHaveTextContent('Pankaj Ram');
    expect(screen.getByTestId('summary-duty-days')).toHaveTextContent('6');
    expect(screen.getByTestId('summary-rest-days')).toHaveTextContent('1');
    expect(cctvMorning.value).toBe('CT Pankaj Ram');

    // Multilingual translation without losing employee name
    await act(async () => {
      await i18n.changeLanguage('hi');
    });
    expect(await screen.findByText('कर्मचारी ड्यूटी इतिहास')).toBeInTheDocument();
    expect(screen.getByText(/पिछले 7 दिन/)).toBeInTheDocument();
    expect(screen.getByTestId('history-employee-name')).toHaveTextContent('Pankaj Ram');

    await act(async () => {
      await i18n.changeLanguage('mr');
    });
    expect(await screen.findByText('कर्मचारी कर्तव्य इतिहास')).toBeInTheDocument();
    expect(screen.getByText(/मागील ७ दिवस/)).toBeInTheDocument();

    // Escape closes popup cleanly, focusing cell reopens from cache without repeating API fetch
    fireEvent.keyDown(document, { key: 'Escape' });
    await waitFor(() => {
      expect(screen.queryByTestId('employee-history-popup')).not.toBeInTheDocument();
    });

    const histCallsBeforeReopen = histSpy.mock.calls.length;
    fireEvent.focus(cctvMorning);
    await waitFor(() => {
      expect(screen.getByTestId('employee-history-popup')).toBeInTheDocument();
    });
    expect(histSpy.mock.calls.length).toBe(histCallsBeforeReopen);

    // Employee without history shows explicit empty state message
    const rest1 = screen.getByTestId('rest-1-name') as HTMLTextAreaElement;
    fireEvent.focus(rest1);
    fireEvent.change(rest1, { target: { value: 'Vikas', selectionStart: 5 } });
    await waitFor(() => {
      expect(screen.getByTestId('staff-suggestion-0')).toBeInTheDocument();
    });
    fireEvent.mouseDown(screen.getByTestId('staff-suggestion-0'));
    await waitFor(() => {
      expect(screen.getByTestId('history-empty-msg')).toBeInTheDocument();
    });

    searchSpy.mockRestore();
    histSpy.mockRestore();
    await act(async () => {
      await i18n.changeLanguage('en');
    });
  });
});
