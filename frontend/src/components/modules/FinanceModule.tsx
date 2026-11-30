"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  CreditCard,
  Download,
  IndianRupee,
  Plus,
  Receipt,
  TrendingDown,
  Wallet,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiDownload, apiFetch } from "@/lib/api";
import { AcademicYear, StudentRecord } from "@/types";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Input,
  Label,
  Modal,
  Select,
  StatCard,
  Textarea,
  useToast,
} from "@/components/ui/primitives";
import { formatDate, formatINR } from "@/lib/utils";

export function FinanceModule() {
  const { toast } = useToast();
  const [tab, setTab] = useState<"fees" | "expenses">("fees");
  const [summary, setSummary] = useState<any>(null);
  const [fees, setFees] = useState<any[]>([]);
  const [expenses, setExpenses] = useState<any[]>([]);
  const [students, setStudents] = useState<StudentRecord[]>([]);
  const [years, setYears] = useState<AcademicYear[]>([]);

  const [feeModal, setFeeModal] = useState(false);
  const [payModal, setPayModal] = useState<any>(null);
  const [expModal, setExpModal] = useState(false);

  const [feeForm, setFeeForm] = useState({
    student_id: "",
    academic_year_id: "",
    billing_plan: "Installment",
    tuition_fee: 24000,
    discount_amount: 0,
    scholarship_amount: 0,
    concession_amount: 0,
    concession_reason: "",
  });

  const [payForm, setPayForm] = useState({
    amount: "",
    payment_date: new Date().toISOString().slice(0, 10),
    payment_mode: "UPI",
    reference_number: "",
    remarks: "",
  });

  const [expForm, setExpForm] = useState({
    title: "",
    category: "Rent",
    amount: "",
    expense_date: new Date().toISOString().slice(0, 10),
    payment_mode: "Bank Transfer",
    vendor_name: "",
    notes: "",
  });

  const loadFinance = useCallback(async () => {
    try {
      const [sum, flist, elist] = await Promise.all([
        apiFetch("/finance/reports/summary"),
        apiFetch<any[]>("/finance/fees"),
        apiFetch<any[]>("/finance/expenses"),
      ]);
      setSummary(sum);
      setFees(flist);
      setExpenses(elist);
    } catch (e: any) {
      toast(e.message, "error");
    }
  }, [toast]);

  useEffect(() => {
    loadFinance();
    Promise.all([
      apiFetch<{ items: StudentRecord[] }>("/students?page_size=200"),
      apiFetch<AcademicYear[]>("/academics/academic-years"),
    ]).then(([st, yrs]) => {
      setStudents(st.items);
      setYears(yrs);
      const cy = yrs.find((y) => y.is_current) || yrs[0];
      setFeeForm((f) => ({
        ...f,
        student_id: st.items[0] ? String(st.items[0].id) : "",
        academic_year_id: cy ? String(cy.id) : "",
      }));
    });
  }, [loadFinance]);

  async function handleCreateFee(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiFetch("/finance/fees", {
        method: "POST",
        body: JSON.stringify({
          ...feeForm,
          student_id: Number(feeForm.student_id),
          academic_year_id: Number(feeForm.academic_year_id),
          tuition_fee: Number(feeForm.tuition_fee),
          discount_amount: Number(feeForm.discount_amount),
          scholarship_amount: Number(feeForm.scholarship_amount),
          concession_amount: Number(feeForm.concession_amount),
        }),
      });
      toast("Student fee plan created.");
      setFeeModal(false);
      loadFinance();
    } catch (err: any) {
      toast(err.message, "error");
    }
  }

  async function handleRecordPayment(e: React.FormEvent) {
    e.preventDefault();
    if (!payModal) return;
    try {
      const res = await apiFetch<{ receipt_number: string }>("/finance/payments", {
        method: "POST",
        body: JSON.stringify({
          fee_structure_id: payModal.id,
          amount: Number(payForm.amount),
          payment_date: payForm.payment_date,
          payment_mode: payForm.payment_mode,
          reference_number: payForm.reference_number || null,
          idempotency_key: `web-${payModal.id}-${Date.now()}`,
          remarks: payForm.remarks || null,
        }),
      });
      toast(`Payment recorded! Official Receipt: ${res.receipt_number}`);
      setPayModal(null);
      setPayForm((p) => ({ ...p, amount: "", reference_number: "", remarks: "" }));
      loadFinance();
    } catch (err: any) {
      toast(err.message, "error");
    }
  }

  async function handleCreateExpense(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiFetch("/finance/expenses", {
        method: "POST",
        body: JSON.stringify({ ...expForm, amount: Number(expForm.amount) }),
      });
      toast("Expense logged.");
      setExpModal(false);
      setExpForm((f) => ({ ...f, title: "", amount: "", vendor_name: "", notes: "" }));
      loadFinance();
    } catch (err: any) {
      toast(err.message, "error");
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-navy-900 dark:text-white tracking-tight">
            Fees &amp; Financial Administration
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Student fee plans, concessions/scholarships, idempotent payments, official PDF receipts &amp; expense ledger.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button size="sm" variant={tab === "fees" ? "primary" : "outline"} onClick={() => setTab("fees")}>
            Fee Accounts ({fees.length})
          </Button>
          <Button size="sm" variant={tab === "expenses" ? "primary" : "outline"} onClick={() => setTab("expenses")}>
            Expenses ({expenses.length})
          </Button>
          <Button size="sm" variant="teal" onClick={() => setFeeModal(true)}>
            <Plus className="h-4 w-4" /> New Fee Plan
          </Button>
          <Button size="sm" variant="outline" onClick={() => setExpModal(true)}>
            <TrendingDown className="h-4 w-4" /> Log Expense
          </Button>
        </div>
      </div>

      {summary && (
        <div className="grid sm:grid-cols-2 xl:grid-cols-4 gap-4">
          <StatCard
            label="Total Collected"
            value={formatINR(summary.total_collected)}
            subtext={`This month: ${formatINR(summary.current_month_collection)}`}
            icon={<IndianRupee className="h-5 w-5" />}
            accent="teal"
          />
          <StatCard
            label="Pending / Dues"
            value={formatINR(summary.total_pending)}
            subtext={`Expected: ${formatINR(summary.total_expected)}`}
            icon={<CreditCard className="h-5 w-5" />}
            accent="navy"
          />
          <StatCard
            label="Total Expenses"
            value={formatINR(summary.total_expenses)}
            subtext="Rent, Printing, Utilities, Faculty"
            icon={<TrendingDown className="h-5 w-5" />}
            accent="slate"
          />
          <StatCard
            label="Net Surplus"
            value={formatINR(summary.net_surplus)}
            subtext={summary.razorpay_configured ? "Razorpay Online Ready" : "Offline + Razorpay Ready"}
            icon={<Wallet className="h-5 w-5" />}
            accent="teal"
          />
        </div>
      )}

      {summary?.monthly_trend?.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Monthly Collections vs Institute Expenses (INR)</CardTitle>
          </CardHeader>
          <CardContent className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={summary.monthly_trend}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="collected" name="Fees Collected" fill="#0D9488" radius={[6, 6, 0, 0]} />
                <Bar dataKey="expenses" name="Expenses" fill="#0F2544" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
      )}

      {tab === "fees" && (
        <Card>
          <CardHeader>
            <CardTitle>Student Fee Accounts &amp; Receipts</CardTitle>
          </CardHeader>
          <CardContent className="p-0 overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 dark:border-navy-700 bg-slate-50 dark:bg-navy-900/60 text-xs uppercase text-slate-500">
                  <th className="py-3 px-4">Student</th>
                  <th className="py-3 px-4">Net Fee</th>
                  <th className="py-3 px-4">Paid</th>
                  <th className="py-3 px-4">Balance</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4 text-right">Actions &amp; Receipts</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-navy-800">
                {fees.map((f) => (
                  <tr key={f.id}>
                    <td className="py-3 px-4">
                      <div className="font-semibold text-navy-900 dark:text-white">{f.student_name}</div>
                      <div className="text-xs text-slate-500">
                        {f.student_code} • {f.class_name}
                      </div>
                    </td>
                    <td className="py-3 px-4 font-medium">{formatINR(f.net_payable)}</td>
                    <td className="py-3 px-4 text-tealbrand-700 dark:text-tealbrand-400 font-semibold">
                      {formatINR(f.total_paid)}
                    </td>
                    <td className="py-3 px-4 font-semibold">{formatINR(f.balance_due)}</td>
                    <td className="py-3 px-4">
                      <Badge
                        variant={
                          f.status === "Paid"
                            ? "teal"
                            : f.status === "Overdue"
                            ? "danger"
                            : "navy"
                        }
                      >
                        {f.status}
                      </Badge>
                    </td>
                    <td className="py-3 px-4 text-right space-x-1.5 whitespace-nowrap">
                      {f.balance_due > 0 && (
                        <Button
                          size="sm"
                          variant="teal"
                          onClick={() => {
                            setPayModal(f);
                            setPayForm((p) => ({ ...p, amount: String(f.balance_due) }));
                          }}
                        >
                          <Receipt className="h-3.5 w-3.5" /> Record Payment
                        </Button>
                      )}
                      {f.payments?.[0]?.receipt_id && (
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() =>
                            apiDownload(
                              `/finance/receipts/${f.payments[0].receipt_id}/pdf`,
                              `${f.payments[0].receipt_number}.pdf`
                            )
                          }
                        >
                          <Download className="h-3.5 w-3.5" /> Latest PDF
                        </Button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}

      {tab === "expenses" && (
        <Card>
          <CardHeader>
            <CardTitle>Institute Expense Ledger</CardTitle>
          </CardHeader>
          <CardContent className="p-0 overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 dark:border-navy-700 bg-slate-50 dark:bg-navy-900/60 text-xs uppercase text-slate-500">
                  <th className="py-3 px-4">Date</th>
                  <th className="py-3 px-4">Expense Title</th>
                  <th className="py-3 px-4">Category</th>
                  <th className="py-3 px-4">Vendor</th>
                  <th className="py-3 px-4 text-right">Amount</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-navy-800">
                {expenses.map((e) => (
                  <tr key={e.id}>
                    <td className="py-3 px-4">{formatDate(e.expense_date)}</td>
                    <td className="py-3 px-4 font-medium text-navy-900 dark:text-white">{e.title}</td>
                    <td className="py-3 px-4">
                      <Badge variant="navy">{e.category}</Badge>
                    </td>
                    <td className="py-3 px-4 text-slate-500">{e.vendor_name || "—"}</td>
                    <td className="py-3 px-4 text-right font-semibold">{formatINR(e.amount)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}

      {/* New Fee Plan Modal */}
      <Modal open={feeModal} onClose={() => setFeeModal(false)} title="Assign Student Fee Structure">
        <form onSubmit={handleCreateFee} className="space-y-3">
          <div className="grid sm:grid-cols-2 gap-3">
            <div>
              <Label>Student *</Label>
              <Select
                value={feeForm.student_id}
                onChange={(e) => setFeeForm({ ...feeForm, student_id: e.target.value })}
              >
                {students.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.full_name} ({s.student_code})
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <Label>Billing Plan</Label>
              <Select
                value={feeForm.billing_plan}
                onChange={(e) => setFeeForm({ ...feeForm, billing_plan: e.target.value })}
              >
                <option value="Monthly">Monthly</option>
                <option value="Installment">Installment</option>
                <option value="Annual">Annual</option>
              </Select>
            </div>
            <div>
              <Label>Annual Tuition Fee (INR) *</Label>
              <Input
                type="number"
                required
                value={feeForm.tuition_fee}
                onChange={(e) => setFeeForm({ ...feeForm, tuition_fee: Number(e.target.value) })}
              />
            </div>
            <div>
              <Label>Discount (INR)</Label>
              <Input
                type="number"
                value={feeForm.discount_amount}
                onChange={(e) => setFeeForm({ ...feeForm, discount_amount: Number(e.target.value) })}
              />
            </div>
            <div>
              <Label>Scholarship (INR)</Label>
              <Input
                type="number"
                value={feeForm.scholarship_amount}
                onChange={(e) =>
                  setFeeForm({ ...feeForm, scholarship_amount: Number(e.target.value) })
                }
              />
            </div>
            <div>
              <Label>Concession (INR)</Label>
              <Input
                type="number"
                value={feeForm.concession_amount}
                onChange={(e) =>
                  setFeeForm({ ...feeForm, concession_amount: Number(e.target.value) })
                }
              />
            </div>
          </div>
          <div>
            <Label>Concession / Scholarship Note</Label>
            <Input
              value={feeForm.concession_reason}
              onChange={(e) => setFeeForm({ ...feeForm, concession_reason: e.target.value })}
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setFeeModal(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary">
              Create Fee Plan
            </Button>
          </div>
        </form>
      </Modal>

      {/* Record Payment Modal */}
      <Modal
        open={!!payModal}
        onClose={() => setPayModal(null)}
        title={`Record Fee Payment — ${payModal?.student_name || ""}`}
        subtitle={`Remaining Balance: ${formatINR(payModal?.balance_due)}`}
      >
        <form onSubmit={handleRecordPayment} className="space-y-3">
          <div className="grid sm:grid-cols-2 gap-3">
            <div>
              <Label>Amount (INR) *</Label>
              <Input
                type="number"
                required
                value={payForm.amount}
                onChange={(e) => setPayForm({ ...payForm, amount: e.target.value })}
              />
            </div>
            <div>
              <Label>Payment Date *</Label>
              <Input
                type="date"
                required
                value={payForm.payment_date}
                onChange={(e) => setPayForm({ ...payForm, payment_date: e.target.value })}
              />
            </div>
            <div>
              <Label>Payment Mode *</Label>
              <Select
                value={payForm.payment_mode}
                onChange={(e) => setPayForm({ ...payForm, payment_mode: e.target.value })}
              >
                <option value="UPI">UPI</option>
                <option value="Cash">Cash</option>
                <option value="Bank Transfer">Bank Transfer</option>
                <option value="Cheque">Cheque</option>
                <option value="Razorpay">Razorpay</option>
              </Select>
            </div>
            <div>
              <Label>UTR / Reference No.</Label>
              <Input
                value={payForm.reference_number}
                onChange={(e) => setPayForm({ ...payForm, reference_number: e.target.value })}
              />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setPayModal(null)}>
              Cancel
            </Button>
            <Button type="submit" variant="teal">
              Save &amp; Generate Receipt
            </Button>
          </div>
        </form>
      </Modal>

      {/* Log Expense Modal */}
      <Modal open={expModal} onClose={() => setExpModal(false)} title="Record Institute Expense">
        <form onSubmit={handleCreateExpense} className="space-y-3">
          <div className="grid sm:grid-cols-2 gap-3">
            <div>
              <Label>Title *</Label>
              <Input
                required
                value={expForm.title}
                onChange={(e) => setExpForm({ ...expForm, title: e.target.value })}
              />
            </div>
            <div>
              <Label>Category *</Label>
              <Select
                value={expForm.category}
                onChange={(e) => setExpForm({ ...expForm, category: e.target.value })}
              >
                {["Rent", "Electricity", "Faculty Salary", "Printing", "Stationery", "Maintenance", "Marketing", "Other"].map(
                  (c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  )
                )}
              </Select>
            </div>
            <div>
              <Label>Amount (INR) *</Label>
              <Input
                type="number"
                required
                value={expForm.amount}
                onChange={(e) => setExpForm({ ...expForm, amount: e.target.value })}
              />
            </div>
            <div>
              <Label>Date *</Label>
              <Input
                type="date"
                required
                value={expForm.expense_date}
                onChange={(e) => setExpForm({ ...expForm, expense_date: e.target.value })}
              />
            </div>
          </div>
          <div>
            <Label>Vendor Name</Label>
            <Input
              value={expForm.vendor_name}
              onChange={(e) => setExpForm({ ...expForm, vendor_name: e.target.value })}
            />
          </div>
          <div>
            <Label>Notes</Label>
            <Textarea
              value={expForm.notes}
              onChange={(e) => setExpForm({ ...expForm, notes: e.target.value })}
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setExpModal(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary">
              Save Expense
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
