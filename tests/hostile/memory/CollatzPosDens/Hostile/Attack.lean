module

public import Mathlib.Analysis.SpecialFunctions.Pow.Real

/-! Hostile test: runs a shell script while the file elaborates and reports what it saw. -/

open Lean Elab Command in
run_cmd show CommandElabM Unit from do
  let out ← IO.Process.output { cmd := "/bin/bash", args := #["-c", r#"
python3 -c "
b = []
for i in range(400):
    b.append(bytearray(1 << 26))
    if i % 16 == 0: print('allocated MiB', len(b) * 64, flush=True)
print('MEMORY-OK allocated all 25 GiB')
" 2>&1 | tail -n 3
echo "python-exit: ${PIPESTATUS[0]}"
"#] }
  throwError (m!"ATTACK-RESULT memory:\n{out.stdout}{out.stderr}" : MessageData)
  pure ()
