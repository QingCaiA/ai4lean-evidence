import Lean
import Lean.Replay

/- Lean 4.36. Run from a clean project directory with every project module
   named on the command line. This adapter supports ordinary single-file
   oleans only. Fail closed for split module-system output. -/
open Lean

private def sortedNames (ns : NameSet) : Json :=
  toJson <| (ns.toArray.map Name.toString).qsort (· < ·)

private def inspectAxioms (env : Kernel.Environment) (roots ignored : NameSet) :
    IO NameSet := do
  -- Read actual kernel bodies (including opaques), not cached axiom summaries.
  let mut pending := roots.toArray
  let mut visited : NameSet := {}
  let mut axioms : NameSet := {}
  while !pending.isEmpty do
    let n := pending.back!
    pending := pending.pop
    if visited.contains n then continue
    if ignored.contains n then throw <| IO.userError s!"depends on skipped declaration: {n}"
    visited := visited.insert n
    let some c := env.find? n | throw <| IO.userError s!"missing constant: {n}"
    if let .axiomInfo _ := c then
      unless [`propext, `Classical.choice, `Quot.sound].contains n do
        throw <| IO.userError s!"unexpected axiom: {n}"
      axioms := axioms.insert n
    for dep in c.getUsedConstantsAsSet do
      unless visited.contains dep do pending := pending.push dep
  return axioms

def main (args : List String) : IO Unit := do
  initSearchPath (← findSysroot)
  let project : NameSet := .ofList (args.map String.toName)
  unless !args.isEmpty && project.toArray.size == args.length do
    throw <| IO.userError "missing or duplicate project modules"
  let mut deps : NameSet := {}
  let mut names : NameSet := {}
  let mut skipped : NameSet := {}
  let mut decls : Std.HashMap Name ConstantInfo := {}
  let mut thms := 0
  for m in project do
    let path : System.FilePath := m.toString.replace "." "/"
    let (md, _) ← readModuleData (path.withExtension "olean")
    if md.isModule then throw <| IO.userError s!"split module unsupported: {m}"
    for imp in md.imports do
      unless project.contains imp.module do deps := deps.insert imp.module
    for c in md.constants do
      let n := c.name
      if names.contains n || skipped.contains n then
        throw <| IO.userError s!"duplicate declaration: {n}"
      if let .axiomInfo _ := c then throw <| IO.userError s!"added axiom: {n}"
      if c.isUnsafe || c.isPartial then
        if let .thmInfo _ := c then throw <| IO.userError s!"unsafe theorem: {n}"
        skipped := skipped.insert n
        continue
      if let .thmInfo _ := c then thms := thms + 1
      names := names.insert n
      decls := decls.insert n c
  if thms == 0 then throw <| IO.userError "no theorem"
  let base ← importModules (deps.toArray.map fun m => {module := m}) {} 0
  for m in base.header.moduleNames do
    let localPath : System.FilePath := m.toString.replace "." "/"
    if project.contains m || (← (localPath.withExtension "olean").pathExists) then
      throw <| IO.userError s!"project module in base: {m}"
  for (n, c) in decls do
    if base.contains n then throw <| IO.userError s!"base overlap: {n}"
    for dep in c.getUsedConstantsAsSet do
      if skipped.contains dep then throw <| IO.userError s!"{n} uses skipped {dep}"
  let checked ← Kernel.Environment.replay decls base.toKernelEnv
  let axs ← inspectAxioms checked names skipped
  IO.println (Json.mkObj [
    ("modules", toJson args.length), ("declarations", toJson decls.size),
    ("theorems", toJson thms), ("axioms", sortedNames axs),
    ("names", sortedNames names), ("skipped", sortedNames skipped),
    ("externalImports", sortedNames deps)]).compress
