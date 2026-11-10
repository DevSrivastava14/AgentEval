import { useOutletContext } from "react-router-dom"
import { AggregateTable } from "@/components/metrics/AggregateTable"
import { FieldList, SectionTitle, Stored } from "@/components/ui/Record"
import { StatusMark } from "@/components/ui/StatusMark"
import { caseCounts } from "@/domain/readings"

function RunSummary() {
  const { run } = useOutletContext()
  const counts = caseCounts(run)
  return (
    <div className="space-y-14">
      <section>
        <SectionTitle
          kicker="Provenance"
          title="How this run was recorded"
          text="The values below are the stored record. The run file does not contain an API key."
        />
        <FieldList
          items={[
            ["Schema", run.schema_version],
            ["Run", run.run_id],
            ["Created", run.created_at],
            ["Status", run.status],
            ["Entrypoint", run.runner.entrypoint],
            ["Remaining only", run.runner.remaining_only],
            ["Agent clock", run.agent_clock_date],
          ].map(([label, value]) => ({ label, value: <Stored value={value} /> }))}
        />
      </section>

      <section>
        <SectionTitle kicker="Failure" title="Run failure record" />
        {run.failure === null ? (
          <p className="border-l-2 border-line pl-4 text-sm">failure is null.</p>
        ) : (
          <FieldList
            items={[
              ["Phase", run.failure.phase],
              ["Case ordinal", run.failure.case_ordinal],
              ["Error type", run.failure.error_type],
              ["Error message", run.failure.error_message],
            ].map(([label, value]) => ({ label, value: <Stored value={value} /> }))}
          />
        )}
      </section>

      <section>
        <SectionTitle kicker="Dataset" title="Dataset and prompt" />
        <FieldList
          items={[
            ["Dataset", run.dataset.id],
            ["Version", run.dataset.version],
            ["Case count", run.dataset.case_count],
            ["Dataset v1 used", run.dataset.dataset_v1_used],
            ["Reference date", run.dataset.reference_date],
            ["Prompt version", run.prompt.version],
            ["Prompt sha256", run.prompt.sha256],
          ].map(([label, value]) => ({ label, value: <Stored value={value} /> }))}
        />
      </section>

      <section>
        <SectionTitle kicker="Models" title="Agent, formatter, and judge" />
        <div className="grid gap-8 lg:grid-cols-3">
          <ModelBlock title="Agent" record={run.agent} extra={[["Temperature", run.agent.temperature]]} />
          <ModelBlock
            title="Answer formatter"
            record={run.answer_formatter}
            extra={[["Response format", run.answer_formatter.response_format]]}
          />
          <ModelBlock
            title="Judge"
            record={run.judge}
            extra={[
              ["Temperature", run.judge.temperature],
              ["Max tokens", run.judge.max_tokens],
              ["Timeout seconds", run.judge.timeout_seconds],
              ["Max retries", run.judge.max_retries],
            ]}
          />
        </div>
      </section>

      <section>
        <SectionTitle kicker="Configuration" title="Flags and configured metrics" />
        <FieldList
          items={[
            ["Use cache", run.configuration.use_cache],
            ["Write cache", run.configuration.write_cache],
            ["Run async", run.configuration.run_async],
            ["Inspect after run", run.configuration.inspect_after_run],
          ].map(([label, value]) => ({ label, value: <Stored value={value} /> }))}
        />
        <div className="mt-4 overflow-x-auto border-t border-line">
          <table className="w-full min-w-[36rem] border-collapse text-left">
            <thead>
              <tr className="font-mono text-[11px] tracking-[0.14em] text-ink/60 uppercase">
                <th className="py-3 pr-4 font-medium">Metric</th>
                <th className="py-3 pr-4 font-medium">Threshold</th>
                <th className="py-3 pr-4 font-medium">Evaluation params</th>
                <th className="py-3 font-medium">Evaluation steps</th>
              </tr>
            </thead>
            <tbody>
              {run.configuration.metrics.map((metric) => (
                <tr key={metric.name} className="border-t border-line align-top">
                  <td className="py-3 pr-4 text-sm">{metric.name}</td>
                  <td className="py-3 pr-4 font-mono text-xs">{metric.threshold}</td>
                  <td className="py-3 pr-4">
                    {Object.hasOwn(metric, "evaluation_params") ? <Stored value={metric.evaluation_params} /> : <span className="font-mono text-xs text-ink/50">omitted</span>}
                  </td>
                  <td className="py-3">
                    {Object.hasOwn(metric, "evaluation_steps") ? <Stored value={metric.evaluation_steps} /> : <span className="font-mono text-xs text-ink/50">omitted</span>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section>
        <SectionTitle kicker="Timing" title="Recorded durations" text="A null field was not given a duration. It is not zero." />
        <FieldList
          items={[
            ["Started", run.timing.started_at],
            ["Finished", run.timing.finished_at],
            ["Agent seconds", run.timing.agent_seconds],
            ["Judge seconds", run.timing.judge_seconds],
            ["Total seconds", run.timing.total_seconds],
          ].map(([label, value]) => ({ label, value: <Stored value={value} /> }))}
        />
      </section>

      <section>
        <SectionTitle kicker="Stage 1" title="Trace attachment" />
        <FieldList
          items={[
            ["Status", run.stage1.status],
            ["Source sha256", run.stage1.source_sha256],
            ["Attached ordinals", run.stage1.attached_ordinals],
            ["Reason", run.stage1.reason],
            ["Tool alignment", run.stage1.tool_alignment],
          ].map(([label, value]) => ({ label, value: <Stored value={value} /> }))}
        />
      </section>

      <section>
        <SectionTitle kicker="Cases" title="Case status counts" text="Counts of the case_status values stored on this run." />
        <div className="grid grid-cols-2 gap-px bg-line sm:grid-cols-5">
          {Object.entries(counts).map(([status, count]) => (
            <div key={status} className="bg-paper px-3 py-4">
              <StatusMark status={status} />
              <p className="mt-2 font-serif text-3xl">{count}</p>
            </div>
          ))}
        </div>
      </section>

      <section>
        <SectionTitle kicker="Stage 1" title="Stage 1 aggregates" />
        <AggregateTable title="Stage 1 aggregates" rows={run.aggregates.stage1} empty="This run has no stage 1 aggregate rows." />
      </section>
      <section>
        <SectionTitle kicker="Stage 2" title="Stage 2 aggregates" />
        <AggregateTable title="Stage 2 aggregates" rows={run.aggregates.stage2} empty="This run has no stage 2 aggregate rows." />
      </section>
    </div>
  )
}

function ModelBlock({ title, record, extra }) {
  return (
    <div>
      <h3 className="font-serif text-2xl">{title}</h3>
      <FieldList
        items={[
          ["Provider", record.provider],
          ["Model", record.model],
          ...extra,
        ].map(([label, value]) => ({ label, value: <Stored value={value} /> }))}
      />
    </div>
  )
}

export { RunSummary }
