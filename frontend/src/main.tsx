import { useEffect, useRef, useState, type ReactNode } from 'react';
import { createRoot } from 'react-dom/client';
import {
  ArrowLeftRight,
  ArrowRight,
  Check,
  CheckCircle2,
  ChevronRight,
  CircleAlert,
  CornerDownRight,
  Download,
  FileSpreadsheet,
  FileUp,
  FolderOpen,
  History,
  Layers3,
  PackageCheck,
  Plus,
  Search,
  SlidersHorizontal,
  Split,
  TriangleAlert,
  X,
  XCircle,
} from 'lucide-react';
import './styles.css';

type Status = 'PASS' | 'FLAG' | 'CHECK';
type RecordRow = {
  source_row: number;
  doc: string;
  original: Record<string, string>;
  values: Record<string, string>;
  continuation: boolean;
  row_status: Status;
  doc_decision: 'CLEAN_EXPORT' | 'REJECTED_WHOLE_DOC';
  codes: string[];
  reasons: string[];
  blocked_by: number[];
};
type Change = {
  id: number;
  source_row: number;
  column_name: string;
  original_value: string;
  cleaned_value: string;
  rule_code: string;
  confirmed_by: string | null;
  confirmed_at: number | null;
};
type Review = { id: string; filename: string; rows: RecordRow[]; changes: Change[]; pending: boolean };
type Filter = 'All rows' | 'Flagged' | 'Check' | 'Linked' | 'Ready';
const filters: Filter[] = ['All rows', 'Flagged', 'Check', 'Linked', 'Ready'];
const safe = (r: RecordRow) => r.doc_decision === 'CLEAN_EXPORT';
const category = (r: RecordRow): Filter =>
  safe(r) ? 'Ready' : r.row_status === 'PASS' ? 'Linked' : r.row_status === 'CHECK' ? 'Check' : 'Flagged';
const visible = (value: string) =>
  value
    .replace(/[\u200B-\u200D\uFEFF]/g, '⟨ZW⟩')
    .replace(/ /g, '·')
    .replace(/\t/g, '⇥')
    .replace(/\n/g, '↵');
const key = '/api/sessions/';
const icons = { PASS: CheckCircle2, CHECK: TriangleAlert, FLAG: XCircle };
function Badge({ row }: { row: RecordRow }) {
  const Icon = icons[row.row_status];
  return (
    <span className={'badge ' + row.row_status}>
      <Icon />
      {row.row_status}
    </span>
  );
}
async function request(path: string, options?: RequestInit): Promise<Review> {
  const r = await fetch(path, options);
  if (!r.ok) {
    const data = await r.json().catch(() => null);
    throw Error(typeof data?.detail === 'string' ? data.detail : 'Could not process these files.');
  }
  return r.json();
}
function Dialog({ title, close, children }: { title: string; close: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    ref.current?.showModal();
  }, []);
  return (
    <dialog ref={ref} onCancel={close}>
      <div className="flex items-center justify-between">
        <h2>{title}</h2>
        <button aria-label="Close" onClick={close}>
          <X />
        </button>
      </div>
      {children}
    </dialog>
  );
}
function Downloads({ review, reviewChanges }: { review: Review; reviewChanges: () => void }) {
  const clean = review.rows.filter(safe).length;
  return (
    <>
      {review.pending && (
        <p className="alert">
          <CircleAlert />
          Confirm proposed changes to unlock clean exports.
        </p>
      )}
      {(['clean_ready.xlsx', 'clean_ready_utf8bom.csv', 'rejected_rows.xlsx'] as const).map((file, i) => {
        const count = i === 2 ? review.rows.length - clean : clean;
        const disabled = i < 2 && review.pending;
        return (
          <a
            key={file}
            className="download"
            href={disabled ? undefined : key + review.id + '/files/' + file}
            aria-disabled={disabled}
          >
            <FileSpreadsheet />
            <div>
              <strong>{file}</strong>
              <small>
                {count} rows · {['Text-formatted codes', 'UTF-8 with BOM', 'Original values and reasons'][i]}
              </small>
            </div>
            <Download />
          </a>
        );
      })}
      {review.pending && (
        <button className="primary" onClick={reviewChanges}>
          Review changes
          <ArrowRight />
        </button>
      )}
    </>
  );
}
function Upload({ start, loading }: { start: (body?: FormData) => void; loading: boolean }) {
  const [transfer, setTransfer] = useState<File>();
  const [master, setMaster] = useState<File>();
  return (
    <>
      <p>Upload one transfer sheet and one item master. Use a single worksheet or UTF-8 CSV.</p>
      {(
        [
          ['Stock transfers', transfer, setTransfer, 'doc, source, destination, sku, uom, qty · optional date'],
          ['Item master', master, setMaster, 'sku, uom'],
        ] as const
      ).map(([name, file, setFile, hint]) => (
        <label
          key={name}
          className="upload"
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault();
            setFile(e.dataTransfer.files[0]);
          }}
        >
          <FileUp />
          <div>
            <strong>{file?.name || name}</strong>
            <small>{hint}</small>
          </div>
          <input
            type="file"
            aria-label={name}
            accept=".csv,.xlsx"
            onChange={(e) => setFile(e.target.files?.[0])}
          />
        </label>
      ))}
      <div className="flex flex-wrap gap-3">
        <button
          disabled={!transfer || !master || loading}
          className="primary"
          onClick={() => {
            const form = new FormData();
            form.set('transfer', transfer!);
            form.set('master', master!);
            start(form);
          }}
        >
          Validate files <ArrowRight />
        </button>
        <button disabled={loading} onClick={() => start()}>
          Load demo
        </button>
      </div>
    </>
  );
}
function App() {
  const [review, setReview] = useState<Review>();
  const [dialog, setDialog] = useState<'files' | 'changes' | 'upload'>();
  const [query, setQuery] = useState('');
  const [filter, setFilter] = useState<Filter>('All rows');
  const [selected, setSelected] = useState(0);
  const [name, setName] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const details = useRef<HTMLElement>(null);
  const list = useRef<HTMLDivElement>(null);
  const rows = review?.rows ?? [];
  const counts = Object.fromEntries(
    filters.map((f) => [f, f === 'All rows' ? rows.length : rows.filter((r) => category(r) === f).length]),
  );
  const results = rows.filter(
    (r) =>
      (filter === 'All rows' || category(r) === filter) &&
      [r.doc, r.values.sku, String(r.source_row), ...r.codes].some((s) =>
        s.toLowerCase().includes(query.trim().toLowerCase()),
      ),
  );
  const row = results.find((r) => r.source_row === selected) ?? results[0];
  const head =
    row?.continuation && row.doc
      ? rows
          .slice(0, rows.indexOf(row))
          .reverse()
          .find((r) => !r.continuation && r.doc === row.doc)
      : undefined;
  const changeList = review?.changes ?? [];
  const approved = changeList[0];
  const close = () => {
    setDialog(undefined);
    setError('');
  };
  function show(n: number) {
    setSelected(n);
    if (window.innerWidth < 900) details.current?.scrollIntoView({ block: 'start' });
  }
  function focusRoot(n: number) {
    setQuery('');
    setFilter('All rows');
    setSelected(n);
    requestAnimationFrame(() => document.getElementById('row-' + n)?.scrollIntoView({ block: 'nearest' }));
  }
  async function load(path: string, options?: RequestInit) {
    setLoading(true);
    setError('');
    try {
      const data = await request(path, options);
      setReview(data);
      setQuery('');
      setFilter('All rows');
      setName('');
      close();
      setSelected(data.rows.find((r) => r.row_status === 'FLAG')?.source_row ?? data.rows[0]?.source_row);
      localStorage.setItem('importready.last', data.id);
    } catch (e) {
      setError(String(e instanceof Error ? e.message : e));
    } finally {
      setLoading(false);
    }
  }
  useEffect(() => {
    const id = localStorage.getItem('importready.last');
    if (id) void load(key + id);
  }, []);
  function start(body?: FormData) {
    void load(body ? '/api/sessions' : '/api/demo', { method: 'POST', body });
  }
  const openChanges = () => setDialog('changes');
  const errorText = error && (
    <p className="alert" role="alert">
      {error}
    </p>
  );
  return (
    <>
      <header>
        <nav>
          <div className="brand">
            <i>
              <ArrowLeftRight />
            </i>
            ImportReady
          </div>
          <span className="crumb">
            <ChevronRight />
            Stock transfers
          </span>
          <button
            className="new"
            onClick={() => {
              setDialog('upload');
              setError('');
            }}
          >
            <Plus />
            New import
          </button>
        </nav>
      </header>
      <main>
        {!dialog && errorText}
        {!review ? (
          <div className="intro">
            <div>
              <div className="kicker">Stock transfer validation</div>
              <h1>
                Catch incomplete
                <br />
                transfers before import.
              </h1>
              <p>
                Check codes and quantities against your item master. If one row fails, keep the whole transfer
                together for correction.
              </p>
              <div className="flex flex-wrap gap-3">
                <button className="primary" disabled={loading} onClick={() => start()}>
                  {loading ? 'Checking…' : 'Try 60-row demo'}
                  <ArrowRight />
                </button>
                <button onClick={() => setDialog('upload')}>
                  <FolderOpen />
                  Open files
                </button>
              </div>
            </div>
            <section className="sample">
              <div className="flex items-center justify-between">
                <strong>ST-2404</strong>
                <span className="label">Example transfer</span>
              </div>
              {['8', '0', '10'].map((q, i) => (
                <div className="sampleline" key={i}>
                  <span>{'0' + (i + 1)}</span>
                  <strong>{['060', '106', '001'][i]}</strong>
                  <span>Qty {q}</span>
                  <span>{i === 1 ? 'Invalid quantity' : 'Linked return'}</span>
                </div>
              ))}
              <div className="bound">
                <Split />3 rows returned together
              </div>
            </section>
          </div>
        ) : (
          <>
            <section className="heading">
              <div>
                <div className="kicker">Stock transfers</div>
                <h1>Import review</h1>
                <p>
                  <FileSpreadsheet />
                  {review.filename} <span>·</span> {rows.length} rows
                </p>
              </div>
              <div className="buttons">
                {changeList.length > 0 && (
                  <button onClick={openChanges}>
                    {review.pending ? <SlidersHorizontal /> : <History />}
                    {review.pending ? 'Review ' + changeList.length + ' changes' : 'Change history'}
                  </button>
                )}
                <button className="primary" onClick={() => setDialog('files')}>
                  <Download />
                  Exports
                </button>
              </div>
            </section>
            <section className="stats">
              {(
                [
                  ['Ready rows', counts.Ready, PackageCheck, 'green', 'Ready'],
                  ['Flagged', counts.Flagged, XCircle, 'red', 'Flagged'],
                  ['Check dates', counts.Check, TriangleAlert, 'gold', 'Check'],
                  ['Linked returns', counts.Linked, Layers3, 'blue', 'Linked'],
                ] as const
              ).map(([label, num, Icon, tone, f]) => (
                <button
                  key={label}
                  onClick={() => {
                    setFilter(f);
                    setQuery('');
                    if (list.current) list.current.scrollTop = 0;
                  }}
                  className={tone}
                >
                  <i>
                    <Icon />
                  </i>
                  <div>
                    <small>{label}</small>
                    <b>{num}</b>
                  </div>
                </button>
              ))}
            </section>
            <div className="work">
              <section className="sheet">
                <div className="toolbar">
                  <div className="tabs">
                    {filters.map((f) => (
                      <button
                        key={f}
                        aria-pressed={filter === f}
                        onClick={() => {
                          setFilter(f);
                          if (list.current) list.current.scrollTop = 0;
                        }}
                      >
                        {f}
                      </button>
                    ))}
                  </div>
                  <label className="search">
                    <Search />
                    <input
                      aria-label="Search rows"
                      placeholder="Find transfer or SKU"
                      value={query}
                      onChange={(e) => setQuery(e.target.value)}
                    />
                  </label>
                </div>
                <div ref={list} className="tablebox">
                  <table>
                    <thead>
                      <tr>
                        {['Row', 'Transfer', 'SKU', 'UOM', 'Qty', 'Status', 'Routing'].map((label) => (
                          <th key={label}>{label}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {results.map((r) => (
                        <tr
                          key={r.source_row}
                          id={'row-' + r.source_row}
                          className={r.row_status}
                          aria-selected={r === row}
                          onClick={() => show(r.source_row)}
                        >
                          <td>{r.source_row}</td>
                          <td>
                            <button aria-label={'Inspect row ' + r.source_row}>
                              {r.continuation && <CornerDownRight />}
                              {r.doc || 'Unassigned'}
                            </button>
                          </td>
                          <td>{r.values.sku || '—'}</td>
                          <td>{r.values.uom || '—'}</td>
                          <td>{r.values.qty || '—'}</td>
                          <td>
                            <Badge row={r} />
                            {category(r) === 'Linked' && <span className="linked-tag">Returned</span>}
                          </td>
                          <td>{safe(r) ? 'Ready' : r.row_status === 'PASS' ? 'Linked' : 'Return'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {!results.length && <p className="empty">No matching rows.</p>}
                </div>
                <footer>
                  {results.length} of {rows.length} rows{' '}
                  <span>{review.pending ? 'Proposed values · awaiting approval' : 'Validated values'}</span>
                </footer>
              </section>
              <aside ref={details}>
                {row ? (
                  <>
                    <div className="rowtitle">
                      <small>ROW {row.source_row}</small>
                      <Badge row={row} />
                    </div>
                    <h2>{row.doc || 'Unassigned'}</h2>
                    <div className="route">
                      {head?.values.source || row.values.source || '—'} <ArrowRight />{' '}
                      {head?.values.destination || row.values.destination || '—'}
                    </div>
                    <section
                      className={
                        safe(row)
                          ? 'notice pass'
                          : row.row_status === 'CHECK'
                            ? 'notice check'
                            : 'notice returned'
                      }
                    >
                      <strong>
                        {safe(row)
                          ? 'Ready for export'
                          : row.row_status === 'PASS'
                            ? 'Linked return'
                            : 'Whole transfer returned'}
                      </strong>
                      {row.reasons.map((reason, i) => (
                        <p key={reason}>
                          {reason}
                          <code>{row.codes[i]}</code>
                        </p>
                      ))}
                      {row.row_status === 'PASS' && (
                        <p>
                          {safe(row)
                            ? 'All lines in this transfer passed.'
                            : 'This row passed. Another line holds this transfer.'}
                        </p>
                      )}
                      {row.row_status === 'PASS' &&
                        row.blocked_by.map((n) => (
                          <button key={n} onClick={() => focusRoot(n)}>
                            Inspect row {n}
                            <ArrowRight />
                          </button>
                        ))}
                    </section>
                    <dl>
                      {Object.entries(row.values).map(([k, v]) => (
                        <div key={k}>
                          <dt>{k === 'sku' || k === 'uom' ? k.toUpperCase() : k}</dt>
                          <dd>
                            {row.original[k] !== v && <del>{visible(row.original[k])}</del>}
                            {v ||
                              (head && ['doc', 'source', 'destination'].includes(k) ? (
                                <span className="inherited">
                                  {head.values[k]} · row {head.source_row}
                                </span>
                              ) : (
                                '—'
                              ))}
                          </dd>
                        </div>
                      ))}
                    </dl>
                    {row.doc && (
                      <div className="related">
                        <small>LINES IN {row.doc}</small>
                        <div>
                          {rows
                            .filter((r) => r.doc === row.doc)
                            .map((r) => (
                              <button
                                key={r.source_row}
                                aria-current={r === row}
                                onClick={() => focusRoot(r.source_row)}
                                className={r.row_status}
                              >
                                {r.source_row}
                              </button>
                            ))}
                        </div>
                      </div>
                    )}
                  </>
                ) : (
                  <p>Select a row to inspect its transfer.</p>
                )}
              </aside>
            </div>
          </>
        )}
      </main>
      {dialog && (
        <Dialog
          title={
            dialog === 'upload'
              ? 'New import'
              : dialog === 'files'
                ? 'Export files'
                : review?.pending
                  ? 'Review changes'
                  : 'Change history'
          }
          close={close}
        >
          {errorText}
          {dialog === 'upload' && <Upload start={start} loading={loading} />}
          {dialog === 'files' && review && <Downloads review={review} reviewChanges={openChanges} />}
          {dialog === 'changes' && review && (
            <>
              <p>
                {review.pending
                  ? 'Review all proposals before applying them to clean exports.'
                  : 'Confirmed by ' +
                    approved.confirmed_by +
                    ' · ' +
                    new Date(approved.confirmed_at! * 1000).toLocaleString()}
              </p>
              <div className="diff">
                {changeList.map((c) => (
                  <div key={c.id}>
                    <div>
                      <strong>
                        {c.column_name === 'File encoding'
                          ? 'File'
                          : 'Row ' + c.source_row + ' · ' + c.column_name.toUpperCase()}
                      </strong>
                      <small>
                        {c.rule_code === 'UTF8_BOM'
                          ? 'UTF-8 BOM'
                          : c.rule_code.toLowerCase().replaceAll('_', ' ')}
                      </small>
                    </div>
                    <div className="pair">
                      <del>{visible(c.original_value) || '∅'}</del>
                      <ArrowRight />
                      <ins>{visible(c.cleaned_value) || '∅'}</ins>
                    </div>
                  </div>
                ))}
              </div>
              <small>· space &nbsp; ⟨ZW⟩ zero-width character &nbsp; ∅ empty</small>
              {review.pending && (
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    void load(key + review.id + '/confirm', {
                      method: 'POST',
                      headers: { 'Content-Type': 'application/json' },
                      body: JSON.stringify({ confirmed_by: name }),
                    });
                  }}
                >
                  <label>
                    Reviewer name
                    <input
                      required
                      placeholder="Your name"
                      value={name}
                      maxLength={80}
                      onChange={(e) => setName(e.target.value)}
                    />
                  </label>
                  <button type="submit" className="primary" disabled={loading || !name.trim()}>
                    <Check />
                    Confirm {changeList.length} changes
                  </button>
                </form>
              )}
            </>
          )}
        </Dialog>
      )}
    </>
  );
}
createRoot(document.getElementById('root')!).render(<App />);
