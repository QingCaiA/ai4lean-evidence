import AnchorProducts

-- Signature witnesses live outside the subject library.
open AnchorProducts
variable {F : Type} [Field F] [NeZero (2 : F)]
example (γ δ : F) :
    Assoc (F := F) (γ • wedge false) (δ • metric false) ↔ δ = -(γ ^ 2) := problem80 γ δ
example (γ δ : F) :
    Assoc (F := F) (γ • wedge true) (δ • metric true) ↔ δ = -(γ ^ 2) := problem90 γ δ
example (m : Bool) (γ δ : F) :
    InputAssoc m γ δ ↔ δ = -(γ ^ 2) := input_classification m γ δ
example (m : Bool) (γ δ : F) (hg : γ ≠ 0) :
    ChartAssoc m γ δ ↔ δ = -(γ ^ 2) ∨ (Nat.card F = 3 ∧ δ = 1) :=
  chart_classification m γ δ hg
