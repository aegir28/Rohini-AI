package app.rohini.v2.ui

import androidx.appcompat.app.AppCompatDelegate
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.statusBars
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.core.os.LocaleListCompat
import androidx.activity.compose.BackHandler
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.NavBackStackEntry
import androidx.navigation.NavController
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import app.rohini.v2.AppGraph
import app.rohini.v2.ui.components.UrgentBanner
import app.rohini.v2.data.auth.AuthState
import app.rohini.v2.domain.AppLanguage
import app.rohini.v2.domain.CaseScreen
import app.rohini.v2.vm.CaseEntryViewModel
import app.rohini.v2.vm.CaseListViewModel
import app.rohini.v2.vm.ChatViewModel
import app.rohini.v2.vm.ConsentViewModel
import app.rohini.v2.vm.FactsViewModel
import app.rohini.v2.vm.ProgressViewModel
import app.rohini.v2.vm.QuestionsViewModel
import app.rohini.v2.vm.ResultViewModel
import app.rohini.v2.vm.SettingsViewModel
import app.rohini.v2.vm.ShareViewModel
import app.rohini.v2.vm.SignInViewModel
import app.rohini.v2.vm.UploadViewModel
import java.util.Locale

private object R_ {
    const val SIGNIN = "signin"
    const val CONSENT = "consent"
    const val CASES = "cases"
    const val SETTINGS = "settings"
    const val OPEN = "open/{caseId}"
    const val UPLOAD = "upload/{caseId}"
    const val PROGRESS = "progress/{caseId}"
    const val FACTS = "facts/{caseId}"
    const val EARLY = "early/{caseId}"
    const val QUESTIONS = "questions/{caseId}"
    const val RESULT = "result/{caseId}"
    const val CHAT = "chat/{caseId}"
    const val SHARE = "share/{caseId}"
}

private fun screenRoute(s: CaseScreen, id: String) = when (s) {
    CaseScreen.UPLOAD -> "upload/$id"
    CaseScreen.PROGRESS -> "progress/$id"
    CaseScreen.FACTS -> "facts/$id"
    CaseScreen.QUESTIONS -> "questions/$id"
    CaseScreen.RESULT -> "result/$id"
}

@Suppress("UNCHECKED_CAST")
@Composable
private inline fun <reified T : ViewModel> vmOf(crossinline create: () -> T): T =
    viewModel(factory = object : ViewModelProvider.Factory {
        override fun <V : ViewModel> create(modelClass: Class<V>): V = create() as V
    })

private fun NavBackStackEntry.caseId(): String = arguments?.getString("caseId").orEmpty()

private fun applyLocale(l: AppLanguage) = AppCompatDelegate.setApplicationLocales(LocaleListCompat.forLanguageTags(l.tag))

/** Single-activity navigation. Screen choice for a case always comes from server `state` (CaseEntry). */
@Composable
fun RootNav(graph: AppGraph) {
    val nav = rememberNavController()
    val auth by graph.session.state.collectAsStateWithLifecycle()
    val urgent by graph.urgent.entries.collectAsStateWithLifecycle()
    val entry by nav.currentBackStackEntryAsState()
    val route = entry?.destination?.route
    val currentCase = entry?.caseId()?.takeIf { it.isNotEmpty() }
    val phoneLang = Locale.getDefault().language
    val language: () -> AppLanguage = { graph.settings.language ?: AppLanguage.defaultFor(phoneLang) }

    fun afterSignIn() = if (graph.settings.consentAccepted(graph.session.userId.orEmpty())) R_.CASES else R_.CONSENT
    val start = remember { if (auth is AuthState.SignedIn) afterSignIn() else R_.SIGNIN }
    var restored by rememberSaveable { mutableStateOf(false) }

    // signed out (sign-out button, or the server refused the session) -> sign-in, nothing from the account stays on screen
    LaunchedEffect(auth) {
        if (auth is AuthState.SignedOut && route != null && route != R_.SIGNIN) {
            nav.navigate(R_.SIGNIN) { popUpTo(0) { inclusive = true } }
        }
    }
    // process restart: reopen the case the person was in (screen is decided by server state)
    LaunchedEffect(route) {
        if (!restored && route == R_.CASES) {
            restored = true
            graph.local.loadLocation()?.let { nav.navigate("open/${it.caseId}") }
        }
    }

    val entryForCase = currentCase?.let { urgent[it] }
    // urgent: back does nothing until the person presses "continue"
    BackHandler(enabled = entryForCase != null && !entryForCase.acknowledged) { }

    Box(Modifier.fillMaxSize()) {
        Column(Modifier.fillMaxSize()) {
            if (entryForCase != null && entryForCase.acknowledged) UrgentBanner { graph.urgent.reopen(entryForCase.caseId) }
            NavHost(
                nav, startDestination = start,
                modifier = Modifier.weight(1f)
                    .then(if (entryForCase != null && entryForCase.acknowledged) Modifier.consumeWindowInsets(WindowInsets.statusBars) else Modifier)
                    // while the full-screen urgent message is up, TalkBack must not reach the content underneath
                    .then(if (entryForCase != null && !entryForCase.acknowledged) Modifier.clearAndSetSemantics { } else Modifier),
            ) {
                composable(R_.SIGNIN) {
                    val vm = vmOf { SignInViewModel(graph.session, graph.googleSource) }
                    var lang by remember { mutableStateOf(language()) }
                    SignInScreen(vm, lang, { lang = it; graph.settings.language = it; applyLocale(it) }) {
                        nav.navigate(afterSignIn()) { popUpTo(0) { inclusive = true } }
                    }
                }
                composable(R_.CONSENT) {
                    val vm = vmOf { ConsentViewModel(graph.settings) { graph.session.userId } }
                    ConsentScreen(vm) { nav.navigate(R_.CASES) { popUpTo(0) { inclusive = true } } }
                }
                composable(R_.CASES) {
                    val vm = vmOf { CaseListViewModel(graph.repo, graph.connectivity, language) }
                    CaseListScreen(
                        vm,
                        onOpen = { nav.navigate("open/$it") },
                        onNew = { nav.navigate("upload/$it") },
                        onSettings = { nav.navigate(R_.SETTINGS) },
                        onSignedOut = { },
                    )
                }
                composable(R_.SETTINGS) {
                    val vm = vmOf { SettingsViewModel(graph.settings, graph.session, { phoneLang }, graph.repo::revokeAllShares, ::applyLocale) }
                    SettingsScreen(vm, graph) { nav.popBackStack() }
                }
                composable(R_.OPEN, listOf(navArgument("caseId") { type = NavType.StringType })) { e ->
                    val id = e.caseId()
                    val vm = vmOf { CaseEntryViewModel(id, graph.repo, graph.local) }
                    CaseEntryScreen(vm, onRoute = { nav.navigate(screenRoute(it, id)) { popUpTo(R_.OPEN) { inclusive = true } } },
                        onBackToList = { nav.navigate(R_.CASES) { popUpTo(0) } })
                }
                composable(R_.UPLOAD) { e ->
                    val id = e.caseId()
                    val vm = vmOf { UploadViewModel(id, graph.repo, graph.local, graph.connectivity) }
                    UploadScreen(vm, onStarted = { nav.navigate("progress/$id") { popUpTo(R_.CASES) } }, onBack = { nav.popBackStack(R_.CASES, false) })
                }
                composable(R_.PROGRESS) { e ->
                    val id = e.caseId()
                    val vm = vmOf { ProgressViewModel(id, graph.repo, graph.connectivity) }
                    ProgressScreen(vm,
                        onNext = { nav.navigate(screenRoute(it, id)) { popUpTo(R_.CASES) } },
                        onSeeEarly = { nav.navigate("early/$id") },
                        onBack = { nav.popBackStack(R_.CASES, false) }, onUnauthorized = { })
                }
                composable(R_.FACTS) { e ->
                    val id = e.caseId()
                    val vm = vmOf { FactsViewModel(id, graph.repo) }
                    FactsScreen(vm, remember(id) { docNames(graph, id) }, onDone = { nav.navigate("questions/$id") { popUpTo(R_.CASES) } }, onBack = { nav.popBackStack(R_.CASES, false) })
                }
                composable(R_.EARLY) { e ->
                    val id = e.caseId()
                    val vm = vmOf { FactsViewModel(id, graph.repo, readOnly = true) }
                    FactsScreen(vm, remember(id) { docNames(graph, id) }, onDone = { }, onBack = { nav.popBackStack() })
                }
                composable(R_.QUESTIONS) { e ->
                    val id = e.caseId()
                    val vm = vmOf { QuestionsViewModel(id, graph.repo, graph.local) }
                    QuestionsScreen(vm, onSubmitted = { nav.navigate("progress/$id") { popUpTo(R_.CASES) } }, onExit = { nav.popBackStack(R_.CASES, false) })
                }
                composable(R_.RESULT) { e ->
                    val id = e.caseId()
                    val vm = vmOf { ResultViewModel(id, graph.repo, graph.connectivity) }
                    ResultScreen(
                        vm, remember(id) { docNames(graph, id) },
                        onBackToList = { nav.popBackStack(R_.CASES, false) },
                        onNotReady = { nav.navigate("progress/$id") { popUpTo(R_.CASES) } },
                        onRetried = { nav.navigate("progress/$id") { popUpTo(R_.CASES) } },
                        onChat = { nav.navigate("chat/$id") },
                        onShare = { nav.navigate("share/$id") },
                        onDeleted = { nav.popBackStack(R_.CASES, false) },
                    )
                }
                composable(R_.CHAT) { e ->
                    val id = e.caseId()
                    ChatScreen(vmOf { ChatViewModel(id, graph.repo, graph.local, graph.connectivity) }) { nav.popBackStack() }
                }
                composable(R_.SHARE) { e ->
                    val id = e.caseId()
                    ShareScreen(vmOf { ShareViewModel(id, graph.repo, graph.connectivity) }) { nav.popBackStack() }
                }
            }
        }
        // urgent-care: full screen above everything until the person presses "continue"
        if (entryForCase != null && !entryForCase.acknowledged) {
            UrgentScreen(entryForCase) { graph.urgent.acknowledge(entryForCase.caseId) }
        }
    }
}

private fun docNames(graph: AppGraph, caseId: String): Map<String, String> =
    graph.repo.documents(caseId).associate { it.id to it.name }
