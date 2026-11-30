from cmdtoolkit.stages import Stage


class PostVerifyStage(Stage):
    name = "post_verify"
    label = "Post-install package and integration verification"
    order = 130

    def run(self):
        return self.application.verification.verify(
            self.application.effective_stage_map,
            full=False,
            run_validation=False,
        )
