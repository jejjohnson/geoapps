import { dayText } from "../../text";

/** What a clear look rests on, closed until asked for. */
export function HowItWorks({ newest }: { newest: string | null }) {
  return (
    <details>
      <summary>How this is worked out</summary>
      <p className="hint">
        A look counts as clear when we hold the scene and saw the ground, when a validated plume was seen in it, or when its catalog says that less than 30 % of
        the whole scene was cloudy (50 % for EMIT, whose catalog overstates the clouds of many scenes). In that last case the source itself may still have been under a cloud, or clear in a cloudier scene, so it is an estimate.
      </p>
      <p className="hint">A pass in the dark is never clear, whatever cloud cover its catalog gives. A satellite with no catalog here counts only where it showed a plume, and Tanager's catalog lists a scene 30 days or more after the pass.</p>
      <p className="hint">
        "No plume reported" is not proof that nothing leaked: a provider does not say which passes it examined, and publishes late, and another provider may have reported a plume that was never imported here.
        {newest && ` The newest plume we have is from ${dayText(newest)}.`}
      </p>
    </details>
  );
}
