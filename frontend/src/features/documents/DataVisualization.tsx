// SMART-11 — Data Visualization UI
// MUI X Charts Community: bar, line, pie charts (frontend-only fixture data)

import React from 'react';
import { Box, Typography, Paper } from '@mui/material';
import { BarChart } from '@mui/x-charts';
import { LineChart } from '@mui/x-charts';
import { PieChart } from '@mui/x-charts';

const serviceData = [
  { name: 'KTP-el', value: 45 },
  { name: 'KK', value: 30 },
  { name: 'KIA', value: 15 },
  { name: 'Akta', value: 10 },
];

const trendData = [
  { name: 'Sen', value: 12 },
  { name: 'Sel', value: 19 },
  { name: 'Rab', value: 15 },
  { name: 'Kam', value: 22 },
  { name: 'Jum', value: 18 },
  { name: 'Sab', value: 10 },
  { name: 'Min', value: 8 },
];

const statusData = [
  { name: 'Selesai', value: 60 },
  { name: 'Proses', value: 25 },
  { name: 'Ditolak', value: 15 },
];

export function DataVisualization() {
  return (
    <Box sx={{ flexGrow: 1, p: 3, minHeight: 'calc(100vh - 56px)' }}>
      <Box sx={{ mb: 3 }}>
        <Typography variant="h5" component="div" sx={{ fontWeight: 700, letterSpacing: '-0.025em' }}>
          Analisis Data
        </Typography>
        <Typography variant="body2" color="text.secondary">
          Visualisasi data pelayanan publik (data pengujian).
        </Typography>
      </Box>

      <Box sx={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: 3, mb: 3 }}>
        <Paper sx={{ p: 2, borderRadius: '12px', border: '1px solid #E2E8F0', height: 300 }}>
          <Typography variant="subtitle2" component="div" sx={{ mb: 1, fontWeight: 600 }}>
            Layanan Terpopuler
          </Typography>
          <Box sx={{ height: 240 }}>
            <BarChart
              series={[{ name: 'Transaksi', data: serviceData }] as any}
              width="100%"
              height={240}
            />
          </Box>
        </Paper>
        <Paper sx={{ p: 2, borderRadius: '12px', border: '1px solid #E2E8F0', height: 300 }}>
          <Typography variant="subtitle2" component="div" sx={{ mb: 1, fontWeight: 600 }}>
            Tren Waktu
          </Typography>
          <Box sx={{ height: 240 }}>
            <LineChart
              series={[{ name: 'Permintaan', data: trendData }] as any}
              width="100%"
              height={240}
            />
          </Box>
        </Paper>
        <Paper sx={{ p: 2, borderRadius: '12px', border: '1px solid #E2E8F0', height: 300 }}>
          <Typography variant="subtitle2" component="div" sx={{ mb: 1, fontWeight: 600 }}>
            Status Pelayanan
          </Typography>
          <Box sx={{ height: 240 }}>
            <PieChart
              series={[{ name: 'Status', data: statusData }] as any}
              width="100%"
              height={240}
            />
          </Box>
        </Paper>
      </Box>

      <Box>
        <Typography variant="body2" color="text.secondary">
          Data di atas adalah data pengujian sintetis untuk demonstrasi frontend. Tidak ada data kependudukan aktual yang ditampilkan.
        </Typography>
      </Box>
    </Box>
  );
}
