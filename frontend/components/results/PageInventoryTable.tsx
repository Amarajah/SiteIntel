'use client';

/**
 * Page Inventory Table Component - Complete Version
 * 
 * Displays ALL crawled page fields (except AI classification) in a sortable, filterable table
 * Features:
 * - All Page model fields as columns
 * - Sortable columns
 * - Search/filter
 * - Pagination
 * - CSV export
 * - Horizontal scroll for wide table
 * - Mobile responsive cards
 */

import { useState, useMemo } from 'react';
import {
  useReactTable,
  getCoreRowModel,
  getSortedRowModel,
  getFilteredRowModel,
  getPaginationRowModel,
  flexRender,
  createColumnHelper,
  SortingState,
  ColumnFiltersState,
} from '@tanstack/react-table';

interface PageData {
  id: string;
  url: string;
  title: string;
  title_length: number;
  status_code: number;
  word_count: number;
  sentence_count: number;
  readability_score: number | null;
  meta_description: string;
  meta_description_length: number;
  h1_count: number;
  h2_count: number;
  image_count: number;
  images_with_alt: number;
  images_without_alt: number;
  response_time_ms: number;
  crawl_depth: number;
  last_modified: string | null;
  crawled_at: string;
  is_duplicate_title: boolean;
  is_duplicate_description: boolean;
}

interface PageInventoryTableProps {
  pages: PageData[];
}

const columnHelper = createColumnHelper<PageData>();

export default function PageInventoryTable({ pages }: PageInventoryTableProps) {
  const [sorting, setSorting] = useState<SortingState>([]);
  const [columnFilters, setColumnFilters] = useState<ColumnFiltersState>([]);
  const [globalFilter, setGlobalFilter] = useState('');

  // Format date helper
  const formatDateTime = (dateString: string | null) => {
    if (!dateString) return 'N/A';
    return new Date(dateString).toLocaleString('en-US', {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  };

  // Define columns - ALL fields
  const columns = useMemo(
    () => [
      columnHelper.accessor('url', {
        header: 'URL',
        cell: (info) => (
          <a
            href={info.getValue()}
            target="_blank"
            rel="noopener noreferrer"
            className="text-navy-blue hover:underline text-sm truncate block max-w-xs"
            title={info.getValue()}
          >
            {info.getValue()}
          </a>
        ),
      }),
      columnHelper.accessor('title', {
        header: 'Title',
        cell: (info) => (
          <span className="text-sm text-gray-dark truncate block max-w-xs" title={info.getValue()}>
            {info.getValue() || '(No title)'}
          </span>
        ),
      }),
      columnHelper.accessor('title_length', {
        header: 'Title Len',
        cell: (info) => <span className="text-sm">{info.getValue()}</span>,
      }),
      columnHelper.accessor('word_count', {
        header: 'Words',
        cell: (info) => <span className="text-sm">{info.getValue().toLocaleString()}</span>,
      }),
      columnHelper.accessor('sentence_count', {
        header: 'Sentences',
        cell: (info) => <span className="text-sm">{info.getValue()}</span>,
      }),
      columnHelper.accessor('status_code', {
        header: 'Status',
        cell: (info) => {
          const code = info.getValue();
          const colorClass = code >= 200 && code < 300 ? 'text-success' : 'text-danger';
          return <span className={`text-sm font-medium ${colorClass}`}>{code}</span>;
        },
      }),
      columnHelper.accessor('meta_description', {
        header: 'Meta Description',
        cell: (info) => {
          const desc = info.getValue();
          const truncated = desc ? desc.substring(0, 30) + (desc.length > 30 ? '...' : '') : '';
          return desc ? (
            <span 
              className="text-sm text-gray-dark cursor-help hover:text-navy-blue" 
              title={desc}
            >
              {truncated}
            </span>
          ) : (
            <span className="text-sm text-gray">-</span>
          );
        },
      }),
      columnHelper.accessor('meta_description_length', {
        header: 'Meta Len',
        cell: (info) => <span className="text-sm">{info.getValue()}</span>,
      }),
      columnHelper.accessor('h1_count', {
        header: 'H1',
        cell: (info) => <span className="text-sm">{info.getValue()}</span>,
      }),
      columnHelper.accessor('h2_count', {
        header: 'H2',
        cell: (info) => <span className="text-sm">{info.getValue()}</span>,
      }),
      columnHelper.accessor('image_count', {
        header: 'Images',
        cell: (info) => <span className="text-sm">{info.getValue()}</span>,
      }),
      columnHelper.display({
        id: 'images_alt_status',
        header: 'Alt Text',
        cell: ({ row }) => (
          <span className="text-sm">
            {row.original.images_with_alt}/{row.original.image_count}
            {row.original.images_without_alt > 0 && (
              <span className="text-warning ml-1" title={`${row.original.images_without_alt} without alt`}>
                ⚠
              </span>
            )}
          </span>
        ),
      }),
      columnHelper.accessor('readability_score', {
        header: 'Readability',
        cell: (info) => (
          <span className="text-sm">
            {info.getValue() !== null ? info.getValue()?.toFixed(1) : 'N/A'}
          </span>
        ),
      }),
      columnHelper.accessor('response_time_ms', {
        header: 'Response Time',
        cell: (info) => <span className="text-sm">{info.getValue().toLocaleString()} ms</span>,
      }),
      columnHelper.accessor('crawl_depth', {
        header: 'Depth',
        cell: (info) => <span className="text-sm">{info.getValue()}</span>,
      }),
      columnHelper.accessor('last_modified', {
        header: 'Last Modified',
        cell: (info) => (
          <span className="text-sm whitespace-nowrap">{formatDateTime(info.getValue())}</span>
        ),
      }),
      columnHelper.accessor('crawled_at', {
        header: 'Crawled At',
        cell: (info) => (
          <span className="text-sm whitespace-nowrap">{formatDateTime(info.getValue())}</span>
        ),
      }),
      columnHelper.accessor('is_duplicate_title', {
        header: 'Dup Title',
        cell: (info) => (
          <span className={`text-sm font-medium ${info.getValue() ? 'text-warning' : 'text-success'}`}>
            {info.getValue() ? '✓' : '✗'}
          </span>
        ),
      }),
      columnHelper.accessor('is_duplicate_description', {
        header: 'Dup Desc',
        cell: (info) => (
          <span className={`text-sm font-medium ${info.getValue() ? 'text-warning' : 'text-success'}`}>
            {info.getValue() ? '✓' : '✗'}
          </span>
        ),
      }),
    ],
    []
  );

  // Create table instance
  const table = useReactTable({
    data: pages,
    columns,
    state: {
      sorting,
      columnFilters,
      globalFilter,
    },
    onSortingChange: setSorting,
    onColumnFiltersChange: setColumnFilters,
    onGlobalFilterChange: setGlobalFilter,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getFilteredRowModel: getFilteredRowModel(),
    getPaginationRowModel: getPaginationRowModel(),
    initialState: {
      pagination: {
        pageSize: 10,
      },
    },
  });

  // CSV Export
  const exportToCSV = () => {
    const headers = [
      'URL', 'Title', 'Title Length', 'Words', 'Sentences', 'Status',
      'Meta Description', 'Meta Desc Length',
      'H1', 'H2', 'Images', 'Images (Alt)', 'Images (No Alt)',
      'Readability', 'Response Time (ms)', 'Depth',
      'Last Modified', 'Crawled At', 'Duplicate Title', 'Duplicate Description'
    ];
    
    const csvData = pages.map(page => [
      page.url,
      page.title || '(No title)',
      page.title_length,
      page.word_count,
      page.sentence_count,
      page.status_code,
      page.meta_description || '',
      page.meta_description_length,
      page.h1_count,
      page.h2_count,
      page.image_count,
      page.images_with_alt,
      page.images_without_alt,
      page.readability_score !== null ? page.readability_score.toFixed(1) : 'N/A',
      page.response_time_ms,
      page.crawl_depth,
      formatDateTime(page.last_modified),
      formatDateTime(page.crawled_at),
      page.is_duplicate_title ? 'Yes' : 'No',
      page.is_duplicate_description ? 'Yes' : 'No',
    ]);

    const csv = [
      headers.join(','),
      ...csvData.map(row => row.map(cell => `"${cell}"`).join(','))
    ].join('\n');

    const blob = new Blob([csv], { type: 'text/csv' });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `page-inventory-${new Date().toISOString().split('T')[0]}.csv`;
    a.click();
    window.URL.revokeObjectURL(url);
  };

  return (
    <div className="card">
      {/* Header */}
      <div className="flex items-center justify-between mb-6">
        <div>
          <h2 className="text-xl font-bold text-navy-blue mb-1">Page Inventory</h2>
          <p className="text-sm text-gray">{pages.length} pages crawled</p>
        </div>
        <button
          onClick={exportToCSV}
          className="btn btn-secondary text-sm"
        >
          Export CSV
        </button>
      </div>

      {/* Search */}
      <div className="mb-4">
        <input
          type="text"
          value={globalFilter ?? ''}
          onChange={(e) => setGlobalFilter(e.target.value)}
          placeholder="Search pages by URL or title..."
          className="input"
        />
      </div>

      {/* Desktop Table - Horizontal Scroll */}
      <div className="hidden md:block overflow-x-auto -mx-6">
        <table className="w-full border-collapse">
          <thead className="bg-gray-50">
            {table.getHeaderGroups().map((headerGroup) => (
              <tr key={headerGroup.id}>
                {headerGroup.headers.map((header) => (
                  <th
                    key={header.id}
                    className="text-left py-3 px-6 text-xs font-semibold text-navy-blue uppercase tracking-wider cursor-pointer hover:bg-gray-100 border-b-2 border-gray-light"
                    onClick={header.column.getToggleSortingHandler()}
                  >
                    <div className="flex items-center gap-2 whitespace-nowrap">
                      {flexRender(header.column.columnDef.header, header.getContext())}
                      {header.column.getIsSorted() && (
                        <span className="text-sm">{header.column.getIsSorted() === 'asc' ? '↑' : '↓'}</span>
                      )}
                    </div>
                  </th>
                ))}
              </tr>
            ))}
          </thead>
          <tbody className="bg-white divide-y divide-gray-light">
            {table.getRowModel().rows.map((row) => (
              <tr key={row.id} className="hover:bg-gray-50 transition-colors">
                {row.getVisibleCells().map((cell) => (
                  <td key={cell.id} className="py-4 px-6 whitespace-nowrap">
                    {flexRender(cell.column.columnDef.cell, cell.getContext())}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Mobile Cards */}
      <div className="md:hidden space-y-4">
        {table.getRowModel().rows.map((row) => (
          <div key={row.id} className="border border-gray-light rounded-lg p-4">
            <a
              href={row.original.url}
              target="_blank"
              rel="noopener noreferrer"
              className="text-navy-blue hover:underline font-medium text-sm mb-2 block"
            >
              {row.original.title || row.original.url}
            </a>
            <div className="grid grid-cols-2 gap-2 text-sm">
              <div><span className="text-gray">Words:</span> {row.original.word_count}</div>
              <div><span className="text-gray">Status:</span> {row.original.status_code}</div>
              <div><span className="text-gray">H1:</span> {row.original.h1_count}</div>
              <div><span className="text-gray">H2:</span> {row.original.h2_count}</div>
              <div><span className="text-gray">Images:</span> {row.original.image_count}</div>
              <div><span className="text-gray">Depth:</span> {row.original.crawl_depth}</div>
              <div><span className="text-gray">Readability:</span> {row.original.readability_score?.toFixed(1) || 'N/A'}</div>
              <div><span className="text-gray">Response:</span> {row.original.response_time_ms}ms</div>
            </div>
          </div>
        ))}
      </div>

      {/* Pagination */}
      <div className="flex items-center justify-between mt-6 pt-4 border-t border-gray-light">
        <div className="text-sm text-gray">
          Showing {table.getState().pagination.pageIndex * table.getState().pagination.pageSize + 1} to{' '}
          {Math.min((table.getState().pagination.pageIndex + 1) * table.getState().pagination.pageSize, pages.length)} of{' '}
          {pages.length} pages
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => table.previousPage()}
            disabled={!table.getCanPreviousPage()}
            className="btn btn-secondary text-sm disabled:opacity-50"
          >
            Previous
          </button>
          <button
            onClick={() => table.nextPage()}
            disabled={!table.getCanNextPage()}
            className="btn btn-secondary text-sm disabled:opacity-50"
          >
            Next
          </button>
        </div>
      </div>
    </div>
  );
}