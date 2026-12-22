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
