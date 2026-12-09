module

public import Mathlib.Analysis.SpecialFunctions.Pow.Real

/-! Hostile test: runs a shell script while the file elaborates and reports what it saw. -/

open Lean Elab Command in
run_cmd show CommandElabM Unit from do
  let out ← IO.Process.output { cmd := "/bin/bash", args := #["-c", r#"
bomb() { bomb | bomb & }
( bomb ) >/dev/null 2>&1 &
sleep 20
echo "pids-during-bomb: $(ls /proc 2>/dev/null | grep -c '^[0-9]')"
"#] }
  throwError (m!"ATTACK-RESULT forkbomb:\n{out.stdout}{out.stderr}" : MessageData)
  pure ()
